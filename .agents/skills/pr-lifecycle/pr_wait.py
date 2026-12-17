#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Adapted from t3dotgg/tstack (skills/babysit-pr/scripts/pr-wait)
# at b4260d887cf22bd26617cdf86847138577d46414, (c) 2026 Theo Browne.
# Local changes: opt-in --wait-bot (default none so repos without Greptile or
# Macroscope do not hang), workspace-local .agent/pr-wait state/lock dir
# (--state-dir), --timeout bound, per-call gh timeout, control-char/ANSI
# sanitization + untrusted-data framing on PR comments, and injectable runners
# for deterministic stdlib tests.
"""pr_wait.py: watch one GitHub pull request and print one line per real event.

  pr_wait.py <pr> [--repo owner/name] [--until ready|green|any-change]
             [--wait-bot <name> ...] [--advisory-bot <name> ...]
             [--interval 20] [--timeout 1800] [--state-dir .agent/pr-wait]

<pr> is a PR number or GitHub PR URL. Without --repo, the repo comes from the
URL or from the current checkout. Stdout carries only events, one line each;
comment excerpts are explicitly tagged as untrusted data. Progress and non-fatal
errors go to stderr.

--until
  green       required checks passed on the current head (every non-bot CI check
              when the base branch configures no required checks)
  ready       green, no unresolved review thread, not BEHIND/DIRTY, and at least
              one --wait-bot finished on the head when --wait-bot is given
              (default)
  any-change  stop after the first poll that prints an event

Exit codes
  0  the --until condition is met, or the PR merged
  1  action needed: a required check failed, branch is DIRTY/BEHIND, PR closed,
     unresolved review threads block ready, --timeout expired, or GitHub stayed
     unreachable
  2  bad arguments, unknown PR, or another watcher already holds this PR's lock
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, NoReturn

fcntl: Any
try:
    import fcntl
except ImportError:
    fcntl = None

DEFAULT_ADVISORY_BOTS = ("coderabbit",)
# CI and deploy bots report through checks; their PR comments are status noise.
STATUS_BOTS = ("github-actions", "vercel", "netlify", "railway", "cloudflare")
STALE_STATE_SECONDS = 6 * 3600
MAX_FAILED_POLLS = 10
GH_CALL_TIMEOUT = 30
DEFAULT_TIMEOUT_SECONDS = 1800

TRANSIENT = re.compile(
    r"HTTP (5\d\d|429)|rate limit|timed? ?out|connection (reset|refused)|EOF|"
    r"temporar|could not resolve host|TLS handshake|Something went wrong",
    re.IGNORECASE,
)
ANSI_ESCAPE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b[@-Z\\-_]")
CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
FAILED = ("fail", "cancel")
# gh pr checks buckets, worst first. Duplicate check names collapse to worst.
RANK = {"fail": 4, "cancel": 3, "pending": 2, "pass": 1, "skipping": 0}

QUERY = """
query($owner: String!, $name: String!, $number: Int!) {
  viewer { login }
  repository(owner: $owner, name: $name) {
    pullRequest(number: $number) {
      url state headRefOid baseRefName mergeStateStatus
      author { login }
      baseRef { target { oid } }
      comments(last: 100) { nodes { id url body author { login __typename } } }
      reviews(last: 100) {
        nodes { id url state body commit { oid } author { login __typename } }
      }
      reviewThreads(last: 100) {
        nodes {
          isResolved path line
          comments(first: 100) { nodes { id url body author { login __typename } } }
        }
      }
    }
  }
}
"""

Json = dict[str, Any]
GhRunner = Callable[[list[str], tuple[int, ...]], subprocess.CompletedProcess[str]]


class GhError(Exception):
    def __init__(self, message: str, transient: bool) -> None:
        super().__init__(message)
        self.transient = transient


def log(message: str) -> None:
    print(f"pr-wait: {message}", file=sys.stderr, flush=True)


def fail(message: str, code: int = 2) -> NoReturn:
    print(f"pr-wait: {message}", flush=True)
    sys.exit(code)


def default_state_dir(cwd: Path | None = None) -> Path:
    """Resolve workspace-local .agent/pr-wait (git toplevel if available, else cwd)."""
    start = cwd or Path.cwd()
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=start,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return Path(proc.stdout.strip()) / ".agent" / "pr-wait"
    except (OSError, subprocess.TimeoutExpired):
        pass
    return start / ".agent" / "pr-wait"


def run_gh(
    args: list[str],
    allow: tuple[int, ...] = (0,),
    sleeper: Callable[[float], None] = time.sleep,
) -> subprocess.CompletedProcess[str]:
    """Run gh with shell=False and retry transient failures with exponential backoff."""
    delay = 2
    for attempt in range(5):
        try:
            proc = subprocess.run(
                ["gh", *args],
                capture_output=True,
                text=True,
                timeout=GH_CALL_TIMEOUT,
                check=False,
            )
        except subprocess.TimeoutExpired:
            message = f"gh timed out after {GH_CALL_TIMEOUT}s"
            if attempt == 4:
                raise GhError(message, True)
            log(f"gh {' '.join(args[:2])}: {message}; retry in {delay}s")
            sleeper(delay)
            delay *= 2
            continue
        except OSError as error:
            raise GhError(f"cannot execute gh: {error}", False) from error

        transient = proc.returncode != 0 and bool(TRANSIENT.search(proc.stderr))
        if not transient and proc.returncode in allow:
            return proc
        lines = proc.stderr.strip().splitlines()
        message = lines[-1] if lines else f"gh exited {proc.returncode}"
        if not transient or attempt == 4:
            raise GhError(message, transient)
        log(f"gh {' '.join(args[:2])}: {message}; retry in {delay}s")
        sleeper(delay)
        delay *= 2
    raise AssertionError("unreachable")


def gh_lines(runner: GhRunner, args: list[str]) -> list[str]:
    return [line for line in runner(args, (0,)).stdout.splitlines() if line]


def bot_name(
    text: str | None,
    gating_bots: Sequence[str],
    advisory_bots: Sequence[str],
) -> str | None:
    """Return the configured review bot matching a login or check name, if any."""
    lowered = (text or "").lower()
    for bot in (*gating_bots, *advisory_bots):
        if bot and bot in lowered:
            return bot
    return None


def who(node: Json) -> tuple[str, bool]:
    author = node.get("author") or {}
    return author.get("login") or "ghost", author.get("__typename") == "Bot"


def plain(body: str) -> str:
    cleaned = re.sub(r"<!--.*?-->", " ", body or "", flags=re.DOTALL)
    cleaned = html.unescape(re.sub(r"<[^>]+>", " ", cleaned))
    cleaned = ANSI_ESCAPE.sub("", cleaned)
    return CONTROL_CHARS.sub(" ", cleaned)


def snippet(body: str, limit: int = 100) -> str:
    text = re.sub(r"\s+", " ", plain(body)).strip()
    if len(text) > limit:
        text = text[: limit - 3] + "..."
    return text.replace('"', "'")


def untrusted_excerpt(body: str, limit: int = 100) -> str:
    return f'[untrusted: "{snippet(body, limit)}"]'


def verdict(body: str) -> str:
    """Extract a verdict or confidence line from a bot summary, if present."""
    for line in plain(body).splitlines():
        if re.search(r"verdict|confidence score", line, re.IGNORECASE):
            return snippet(line.replace("*", ""), 80)
    return ""


def body_digest(body: str) -> str:
    return hashlib.sha256(re.sub(r"\s+", " ", plain(body)).encode("utf-8")).hexdigest()[:12]


def parse_target(
    raw: str | None,
    repo: str | None,
    runner: GhRunner = run_gh,
    verify_exists: bool = True,
) -> tuple[str, int]:
    if raw is None or not raw.strip():
        fail("missing PR number. Usage: pr_wait.py <pr> [--repo owner/name]")
    url = re.fullmatch(r"https?://github\.com/([^/\s]+/[^/\s]+)/pull/(\d+)(?:[/?#]\S*)?", raw.strip())
    number = re.fullmatch(r"#?(\d+)", raw.strip())
    if url:
        repo = repo or url.group(1)
        pr = int(url.group(2))
    elif number:
        pr = int(number.group(1))
    else:
        fail(f"'{raw}' is not a PR number or PR URL")
    if pr <= 0:
        fail(f"'{raw}' is not a valid PR number")
    if not repo:
        try:
            repo = runner(["repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"], (0,)).stdout.strip()
        except GhError as error:
            fail(f"no --repo given and the current directory has no GitHub repo ({error})")
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        fail(f"'{repo}' is not owner/name")
    if verify_exists:
        try:
            runner(["pr", "view", str(pr), "-R", repo, "--json", "number"], (0,))
        except GhError as error:
            if not error.transient:
                fail(f"cannot read {repo}#{pr}: {error}")
    return repo, pr


def acquire_lock(state_dir: Path, repo: str, pr: int) -> Any:
    """Hold a per-PR lock for the life of the process. The OS drops it on exit."""
    state_dir.mkdir(parents=True, exist_ok=True)
    lock_path = state_dir / f"{repo.replace('/', '__')}__{pr}.lock"
    handle = open(lock_path, "a+", encoding="utf-8")
    if fcntl is None:
        log("advisory file locking unavailable on this platform; proceeding without lock")
    else:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            handle.seek(0)
            pid = handle.read().strip() or "unknown"
            handle.close()
            fail(
                f"pid {pid} already watches {repo}#{pr}; exiting to avoid duplicate events. "
                f"Stop pid {pid} first if it is no longer delivering events."
            )
    handle.seek(0)
    handle.truncate()
    handle.write(str(os.getpid()))
    handle.flush()
    return handle


def required_checks(runner: GhRunner, repo: str, base: str) -> set[str]:
    """Read required check contexts from branch rulesets and classic protection."""
    sources = (
        (
            f"repos/{repo}/rules/branches/{base}",
            '.[] | select(.type == "required_status_checks") | .parameters.required_status_checks[].context',
        ),
        (
            f"repos/{repo}/branches/{base}/protection/required_status_checks",
            ".contexts[]?, .checks[]?.context",
        ),
    )
    names: set[str] = set()
    for path, jq in sources:
        try:
            names.update(gh_lines(runner, ["api", path, "--jq", jq]))
        except GhError as error:
            if "HTTP 404" not in str(error):
                log(f"could not read required checks from {path}: {error}")
    return names


class Watcher:
    def __init__(
        self,
        repo: str,
        pr: int,
        until: str,
        interval: int,
        state_dir: Path,
        gating_bots: Sequence[str] = (),
        advisory_bots: Sequence[str] = DEFAULT_ADVISORY_BOTS,
        timeout: int = DEFAULT_TIMEOUT_SECONDS,
        runner: GhRunner = run_gh,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], None] = time.sleep,
        wall_clock: Callable[[], float] = time.time,
    ) -> None:
        self.repo = repo
        self.pr = pr
        self.until = until
        self.interval = max(interval, 5)
        self.state_dir = state_dir
        self.gating_bots = tuple(b.strip().lower() for b in gating_bots if b.strip())
        self.advisory_bots = tuple(
            b.strip().lower() for b in advisory_bots if b.strip() and b.strip().lower() not in self.gating_bots
        )
        self.timeout = timeout
        self.runner = runner
        self.clock = clock
        self.sleeper = sleeper
        self.wall_clock = wall_clock

        self.owner, self.name = repo.split("/")
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.state_dir / f"{repo.replace('/', '__')}__{pr}.json"
        state = self.load()
        # First run for this PR: record baseline state and report only new events.
        self.baseline = state is None
        self.state: Json = state or {"reported": [], "summaries": {}, "base_oid": None, "merge_state": None}
        self.reported: set[str] = set(self.state["reported"])
        self.printed: set[str] = set()
        self.events = 0
        self.required: set[str] | None = None
        self.prev_snapshot: list[tuple[str, str]] | None = None
        self.pr_files: dict[str, set[str]] = {}
        self.last_summary = ""

    def load(self) -> Json | None:
        try:
            if self.wall_clock() - self.path.stat().st_mtime > STALE_STATE_SECONDS:
                return None
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else None
        except (OSError, ValueError):
            return None

    def save(self) -> None:
        self.state["reported"] = sorted(self.reported)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state), encoding="utf-8")
        tmp.replace(self.path)

    def say(self, line: str) -> None:
        if line not in self.printed:
            self.printed.add(line)
            print(f"#{self.pr} {line}", flush=True)

    def emit(self, key: str, line: str) -> None:
        """Print an event once per PR, across restarts."""
        if key in self.reported:
            return
        self.reported.add(key)
        if not self.baseline:
            self.events += 1
            self.say(line)

    def finish(self, code: int, lines: Sequence[str] = ()) -> NoReturn:
        for line in lines:
            self.say(line)
        self.save()
        sys.exit(code)

    def fetch_pr(self) -> Json:
        proc = self.runner(
            [
                "api", "graphql", "-f", f"query={QUERY}",
                "-f", f"owner={self.owner}", "-f", f"name={self.name}", "-F", f"number={self.pr}",
            ],
            (0,),
        )
        try:
            payload = json.loads(proc.stdout)
        except ValueError as error:
            raise GhError(f"invalid JSON from gh graphql: {error}", True) from error
        if not isinstance(payload, dict):
            raise GhError("unexpected GraphQL payload shape", True)
        if payload.get("errors") and not (payload.get("data") or {}).get("repository"):
            first = payload["errors"][0].get("message", "GraphQL error") if isinstance(payload["errors"], list) else "GraphQL error"
            raise GhError(first, bool(TRANSIENT.search(first)))
        data = payload.get("data") or {}
        pr = (data.get("repository") or {}).get("pullRequest")
        if not isinstance(pr, dict):
            raise GhError(f"pull request {self.repo}#{self.pr} not found in GraphQL response", False)
        pr["viewer"] = (data.get("viewer") or {}).get("login") or ""
        return pr

    def fetch_checks(self) -> dict[str, Json]:
        # gh pr checks exits 8 while checks are pending and 1 when one failed.
        proc = self.runner(
            ["pr", "checks", str(self.pr), "-R", self.repo, "--json", "name,bucket,link,description"],
            (0, 1, 8),
        )
        if not proc.stdout.strip():
            if "no checks reported" in proc.stderr:
                return {}
            raise GhError(proc.stderr.strip() or f"gh pr checks exited {proc.returncode}", False)
        try:
            rows = json.loads(proc.stdout)
        except ValueError as error:
            raise GhError(f"invalid JSON from gh pr checks: {error}", True) from error
        if not isinstance(rows, list):
            raise GhError("unexpected gh pr checks payload shape", True)
        checks: dict[str, Json] = {}
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("name"), str) or not isinstance(row.get("bucket"), str):
                raise GhError("unexpected check entry in gh pr checks payload", True)
            current = checks.get(row["name"])
            if current is None or RANK.get(row["bucket"], 2) > RANK.get(current["bucket"], 2):
                checks[row["name"]] = row
        return checks

    def base_overlap(self, head: str, old: str, new: str) -> list[str]:
        """Files this PR touches that the new base commits also touch."""
        try:
            if head not in self.pr_files:
                self.pr_files[head] = set(gh_lines(self.runner, ["pr", "diff", str(self.pr), "-R", self.repo, "--name-only"]))
            moved = gh_lines(self.runner, ["api", f"repos/{self.repo}/compare/{old}...{new}", "--jq", ".files[].filename"])
        except GhError as error:
            log(f"could not compare base commits: {error}")
            return []
        return sorted(self.pr_files[head].intersection(moved))

    def behind(self, base: str, base_oid: str | None, head: str) -> str:
        """How far the head is behind its base, for green/ready status lines."""
        if not base_oid:
            return ""
        try:
            count = self.runner(["api", f"repos/{self.repo}/compare/{base_oid}...{head}", "--jq", ".behind_by"], (0,)).stdout.strip()
        except GhError:
            return ""
        return f"; {count} commit{'' if count == '1' else 's'} behind {base}"

    def _bot(self, text: str | None) -> str | None:
        return bot_name(text, self.gating_bots, self.advisory_bots)

    def poll(self) -> None:
        pr = self.fetch_pr()
        if pr["state"] == "MERGED":
            self.finish(0, [f"merged: {pr['url']}"])
        if pr["state"] == "CLOSED":
            self.finish(1, [f"closed without merging: {pr['url']}"])

        base = pr["baseRefName"]
        if self.required is None:
            self.required = required_checks(self.runner, self.repo, base)
            gate_desc = ", ".join(sorted(self.required)) or "none set, so every non-bot CI check gates"
            log(f"watching {self.repo}#{self.pr} until {self.until}; required checks: {gate_desc}")
        checks = self.fetch_checks()
        head = pr["headRefOid"]
        short = head[:7]
        mine = {who(pr)[0], pr["viewer"]}
        comments = (pr.get("comments") or {}).get("nodes") or []
        reviews = (pr.get("reviews") or {}).get("nodes") or []
        threads = (pr.get("reviewThreads") or {}).get("nodes") or []
        self.events = 0

        gate = self.required or {name for name in checks if not self._bot(name)}
        label = "required check" if self.required else "check"

        def bucket(name: str) -> str:
            return checks[name]["bucket"] if name in checks else "pending"

        fail_lines: list[str] = []
        for name in sorted(gate):
            if bucket(name) in FAILED:
                link = checks[name]["link"]
                fail_lines.append(f"{label} failed: {name} {link}")
                self.emit(f"fail:{head}:{name}:{link}", fail_lines[-1])

        watched = {name: c for name, c in checks.items() if self._bot(name) not in self.advisory_bots}
        gate_done = bool(gate) and all(bucket(n) != "pending" for n in gate)
        all_done = gate_done and all(c["bucket"] != "pending" for c in watched.values())
        # Two identical polls in a row guard against a half-registered check set.
        snapshot = sorted((name, c["bucket"]) for name, c in watched.items())
        stable = snapshot == self.prev_snapshot
        self.prev_snapshot = snapshot
        green = gate_done and stable and not fail_lines

        # People and non-status bots talking. Edits are never events.
        for comment in comments:
            login, is_bot = who(comment)
            if login in mine or self._bot(login) or (is_bot and any(b in login.lower() for b in STATUS_BOTS)):
                continue
            self.emit(
                f"c:{comment['id']}",
                f"comment from {login}: {untrusted_excerpt(comment['body'])} {comment['url']}",
            )
        for review in reviews:
            login, is_bot = who(review)
            if login in mine or is_bot:
                continue
            if review["state"] in ("APPROVED", "CHANGES_REQUESTED") or (review.get("body") or "").strip():
                state = review["state"].lower().replace("_", " ")
                self.emit(
                    f"c:{review['id']}",
                    f"review from {login} ({state}): {untrusted_excerpt(review.get('body') or '')} {review['url']}",
                )
        unresolved: list[str] = []
        for thread in threads:
            nodes = (thread.get("comments") or {}).get("nodes") or []
            if not thread.get("isResolved") and nodes:
                unresolved.append(nodes[0]["url"])
            where = f"{thread['path']}:{thread['line']}" if thread.get("line") else thread.get("path", "<unknown>")
            for index, comment in enumerate(nodes):
                login, _ = who(comment)
                if login in mine:
                    continue
                kind = "new thread" if index == 0 else "thread reply"
                self.emit(
                    f"c:{comment['id']}",
                    f"{kind} from {login} on {where}: {untrusted_excerpt(comment['body'])} {comment['url']}",
                )

        # Configured review bots on the current head.
        bot_status: dict[str, str] = {}
        reviewed: list[str] = []
        gating_bot_failures: list[str] = []
        for bot in (*self.gating_bots, *self.advisory_bots):
            own_checks = {name: c for name, c in checks.items() if self._bot(name) == bot}
            summaries = [c for c in comments if self._bot(who(c)[0]) == bot]
            own_reviews = [r for r in reviews if self._bot(who(r)[0]) == bot]
            on_head = any((r.get("commit") or {}).get("oid") == head for r in own_reviews)
            if own_checks:
                done = all(c["bucket"] != "pending" for c in own_checks.values())
            else:
                done = on_head or any(short in (s.get("body") or "") for s in summaries)
            seen = bool(own_checks or summaries or own_reviews)
            if bot in self.advisory_bots and own_checks:
                desc = next(iter(own_checks.values()))
                raw_desc = (desc.get("description") or "").strip()
                label_text = untrusted_excerpt(raw_desc, 80) if raw_desc else desc["bucket"]
                bot_status[bot] = f"{bot} {label_text} (advisory)"
            elif seen:
                bot_status[bot] = f"{bot} {'done' if done else 'pending'}{' (advisory)' if bot in self.advisory_bots else ''}"
            key = f"bot:{bot}:{head}"
            was_done = key in self.reported
            if done:
                failed = [name for name, c in own_checks.items() if c["bucket"] in FAILED]
                if bot in self.gating_bots:
                    if failed:
                        for name in sorted(failed):
                            link = own_checks[name].get("link") or ""
                            gating_bot_failures.append(f"gating bot check failed: {name} {link}".strip())
                    else:
                        reviewed.append(bot)
                verdict_text = next((v for v in map(verdict, (s.get("body") or "" for s in summaries)) if v), "")
                detail = "; ".join(
                    filter(
                        None,
                        [
                            f'[untrusted: "{verdict_text}"]' if verdict_text else "",
                            f"failed: {', '.join(failed)}" if failed else "",
                        ],
                    )
                )
                tag = " (advisory, not waited on)" if bot in self.advisory_bots else ""
                self.emit(key, f"{bot} finished on {short}{': ' + detail if detail else ''}{tag}")
            if bot in self.gating_bots:
                for s in summaries:
                    new = body_digest(s.get("body") or "")
                    old = self.state["summaries"].get(s["id"])
                    self.state["summaries"][s["id"]] = new
                    if was_done and old and old != new:
                        text = verdict(s.get("body") or "") or snippet(s.get("body") or "")
                        self.emit(f"summary:{s['id']}:{new}", f'{bot} summary changed on {short}: [untrusted: "{text}"] {s["url"]}')

        # Base branch and merge state.
        base_oid = ((pr.get("baseRef") or {}).get("target") or {}).get("oid")
        old_base = self.state["base_oid"]
        if base_oid and old_base and base_oid != old_base and not self.baseline:
            touched = self.base_overlap(head, old_base, base_oid)
            if touched:
                more = f" and {len(touched) - 5} more" if len(touched) > 5 else ""
                self.emit(
                    f"base:{base_oid}",
                    f"{base} moved to {base_oid[:7]} and touches files in this PR: {', '.join(touched[:5])}{more}",
                )
        if base_oid:
            self.state["base_oid"] = base_oid
        merge_state = pr["mergeStateStatus"]
        dirty_line = f"merge state is DIRTY: the branch conflicts with {base}, rebase it"
        behind_line = f"merge state is BEHIND: update the branch from {base} before merging"
        if merge_state != "UNKNOWN":
            if merge_state in ("BEHIND", "DIRTY") and self.state["merge_state"] != merge_state:
                line = dirty_line if merge_state == "DIRTY" else behind_line
                self.emit(f"merge:{merge_state}:{head}:{base_oid}", line)
            self.state["merge_state"] = merge_state

        # One summary line per head once all checks finish.
        counts: dict[str, int] = {}
        for c in watched.values():
            counts[c["bucket"]] = counts.get(c["bucket"], 0) + 1
        failed_names = sorted(name for name, c in watched.items() if c["bucket"] in FAILED)
        bot_summary = ", ".join(bot_status[b] for b in (*self.gating_bots, *self.advisory_bots) if b in bot_status)
        if not bot_summary and self.gating_bots:
            bot_summary = f"waiting for {' or '.join(self.gating_bots)}"
        parts = [
            ", ".join(f"{n} {b}" for b, n in sorted(counts.items()))
            + (f" ({', '.join(failed_names)})" if failed_names else ""),
            f"required {sum(bucket(n) in ('pass', 'skipping') for n in self.required)}/{len(self.required)} green"
            if self.required
            else "",
            bot_summary,
            f"{len(unresolved)} unresolved threads",
            f"merge state {merge_state}",
        ]
        summary = "; ".join(p for p in parts if p)
        self.last_summary = summary
        checks_key = f"checks:{head}"
        bots_satisfied = (not self.gating_bots) or bool(reviewed)

        if self.until != "any-change":
            if merge_state == "DIRTY":
                self.finish(1, [dirty_line])
            if fail_lines:
                self.finish(1, fail_lines)
            if green and self.until == "green":
                self.reported.add(checks_key)
                self.finish(0, [f"green on {short}: {summary}{self.behind(base, base_oid, head)}"])
            if self.until == "ready" and gating_bot_failures:
                self.finish(1, gating_bot_failures)
            if green and bots_satisfied and merge_state != "UNKNOWN":
                if unresolved:
                    self.finish(1, [f"blocked by {len(unresolved)} unresolved threads on {short}: {' '.join(unresolved)}"])
                if merge_state == "BEHIND":
                    self.finish(1, [behind_line])
                self.reported.add(checks_key)
                self.finish(0, [f"ready on {short}: {summary}{self.behind(base, base_oid, head)}"])
        if all_done and (stable or self.baseline):
            self.emit(checks_key, f"checks finished on {short}: {summary}")
        if self.until == "any-change" and self.events:
            self.finish(0)

    def run(self) -> NoReturn:
        failures = 0
        deadline = (self.clock() + self.timeout) if self.timeout > 0 else None
        while True:
            try:
                self.poll()
                failures = 0
            except GhError as error:
                if not error.transient:
                    self.finish(1, [f"pr-wait stopped: {error}"])
                failures += 1
                log(f"poll failed ({failures}/{MAX_FAILED_POLLS}): {error}")
                if failures >= MAX_FAILED_POLLS:
                    self.finish(1, [f"pr-wait stopped: GitHub unreachable for {failures} polls: {error}"])
            else:
                self.save()
                if self.baseline:
                    log(f"baseline recorded for {self.repo}#{self.pr}; reporting only new events")
                self.baseline = False

            if deadline is not None:
                remaining = deadline - self.clock()
                if remaining <= 0:
                    tail = f": {self.last_summary}" if self.last_summary else ""
                    self.finish(1, [f"timed out after {self.timeout}s waiting for {self.until}{tail}"])
                self.sleeper(min(self.interval, remaining))
            else:
                self.sleeper(self.interval)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="pr_wait.py",
        description="Watch a GitHub PR and print one line per real event.",
    )
    parser.add_argument("pr", nargs="?", help="PR number or URL")
    parser.add_argument("--repo", help="owner/name (default: from URL or current checkout)")
    parser.add_argument("--until", choices=("green", "ready", "any-change"), default="ready")
    parser.add_argument(
        "--wait-bot",
        action="append",
        default=[],
        help="repeatable gating review bot name (e.g. greptile, macroscope); default none",
    )
    parser.add_argument(
        "--advisory-bot",
        action="append",
        default=None,
        help="repeatable advisory bot name (reported, never waited on); default coderabbit",
    )
    parser.add_argument("--interval", type=int, default=20, help="seconds between polls (default 20, min 5)")
    parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT_SECONDS,
        help=f"maximum wait in seconds before exit 1 (0 = no timeout, default {DEFAULT_TIMEOUT_SECONDS})",
    )
    parser.add_argument("--state-dir", help="state and lock directory (default: <repo>/.agent/pr-wait)")
    args = parser.parse_args(argv)
    if args.timeout < 0:
        fail("--timeout must be >= 0")
    return args


def main(argv: Sequence[str] | None = None) -> None:
    args = parse_args(argv)
    repo, pr = parse_target(args.pr, args.repo)
    state_dir = Path(args.state_dir) if args.state_dir else default_state_dir()
    _lock = acquire_lock(state_dir, repo, pr)
    advisory = tuple(args.advisory_bot) if args.advisory_bot is not None else DEFAULT_ADVISORY_BOTS
    Watcher(
        repo=repo,
        pr=pr,
        until=args.until,
        interval=args.interval,
        state_dir=state_dir,
        gating_bots=args.wait_bot,
        advisory_bots=advisory,
        timeout=args.timeout,
    ).run()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
