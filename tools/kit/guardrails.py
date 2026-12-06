"""Deterministic project guardrails and anti-slop health signals.

Turns recurring corrections into checked code invariants instead of growing prose:

- `[[guardrails.ban]]` in `project.toml`: blocking regex/path rules with a
  root-cause fix message (`project-guardrails`, runs in `make check`).
- `bar-lowering`: scans newly added diff lines on the branch for unexplained
  lint/type suppressions, newly skipped tests, or bare error-swallowing blocks.
- `revert-rate` and `adr-ratio`: advisory outcome signals in `make garden` that
  track whether velocity is producing durable quality or hidden slop.
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

from .core import (
    RepoctlError,
    declared_surfaces,
    default_branch,
    load_project,
    package_skill,
    read_text_file,
    repository_files,
    surface_owned_paths,
)
from .gitinfo import git, has_history, path_matches

CODE_EXTENSIONS = (".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".go", ".rs", ".swift", ".kt", ".java", ".rb")
SKIP_SELF_PATHS = ("tools/kit/guardrails.py", "tools/tests/test_guardrails.py")

# Statement/directive patterns on newly added diff lines (anchored to avoid prose/string false positives).
SUPPRESSION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ts-ignore without reason", re.compile(r"//\s*@ts-(?:ignore|expect-error)\s*$")),
    ("eslint-disable without reason", re.compile(r"(?://|/\*)\s*eslint-disable(?:-next-line|-line)?(?:\s+[\w/@,-]+)?\s*(?:\*/)?\s*$")),
    ("noqa without reason", re.compile(r"#\s*noqa(?::\s*[A-Z0-9,\s]+)?\s*$")),
    ("type: ignore without reason", re.compile(r"#\s*type:\s*ignore(?:\[[^\]]+\])?\s*$")),
)
SKIP_TEST_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("skipped test", re.compile(r"^\s*@(?:unittest|pytest\.mark)\.skip(?:If|Unless)?\s*(?:\(|$)")),
    ("skipped test", re.compile(r"^\s*(?:(?:it|test|describe)\.skip|x(?:it|test|describe))\s*\(")),
)
SWALLOW_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("bare error swallow", re.compile(r"^\s*except(?:\s+Exception(?:\s+as\s+\w+)?)?\s*:\s*pass\s*$")),
    ("empty catch block", re.compile(r"\bcatch\s*(?:\([^)]*\))?\s*\{\s*\}")),
)

REVERT_SUBJECT = re.compile(r'^(?:revert\s+"|revert[:(\s])', re.IGNORECASE)
ADR_FILE = re.compile(r"^docs/adr/\d{4}-.*\.md$")
TEST_PATH = re.compile(r"(?:^|/)(?:tests?|__tests__|spec)/|(?:^|/)test_[^/]+\.py$|(?:\.test|\.spec|_test)\.[A-Za-z0-9]+$")


def _as_str_list(value: object) -> list[str] | None:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return list(value)
    return None


def ban_findings(root: Path, project: dict[str, object] | None = None, files: list[str] | None = None) -> list[str]:
    """Enforce declarative `[[guardrails.ban]]` rules from `project.toml`."""
    manifest = project if project is not None else load_project(root)
    table = manifest.get("guardrails")
    if table is None or table == {}:
        return []
    if not isinstance(table, dict):
        return ["project.toml [guardrails] must be a table (ban)"]
    raw_bans = table.get("ban", [])
    if not isinstance(raw_bans, list):
        return ["project.toml [[guardrails.ban]] must be an array of tables"]
    strict_bar = table.get("strict_bar", False)
    if not isinstance(strict_bar, bool):
        return ["project.toml [guardrails].strict_bar must be true or false"]

    errors: list[str] = []
    compiled: list[tuple[str, re.Pattern[str], list[str], list[str], str]] = []
    for index, entry in enumerate(raw_bans, start=1):
        if not isinstance(entry, dict):
            errors.append(f"project.toml [[guardrails.ban]] entry {index} must be a table")
            continue
        rule_id = entry.get("id")
        pattern = entry.get("pattern")
        message = entry.get("message")
        paths = _as_str_list(entry.get("paths", ["**"]))
        allow = _as_str_list(entry.get("allow", []))
        if not isinstance(rule_id, str) or not rule_id.strip():
            errors.append(f"project.toml [[guardrails.ban]] entry {index} needs a non-empty string 'id'")
            continue
        if not isinstance(pattern, str) or not pattern:
            errors.append(f"project.toml [[guardrails.ban]] '{rule_id}' needs a non-empty regex 'pattern'")
            continue
        if not isinstance(message, str) or not message.strip():
            errors.append(f"project.toml [[guardrails.ban]] '{rule_id}' needs a non-empty root-cause 'message'")
            continue
        if not paths or allow is None:
            errors.append(f"project.toml [[guardrails.ban]] '{rule_id}' paths/allow must be strings or arrays of globs")
            continue
        try:
            regex = re.compile(pattern)
        except re.error as error:
            errors.append(f"project.toml [[guardrails.ban]] '{rule_id}' has invalid regex {pattern!r}: {error}")
            continue
        compiled.append((rule_id.strip(), regex, paths, allow, message.strip()))

    if compiled:
        all_files = files if files is not None else repository_files(root)
        for rel_path in sorted(all_files):
            if rel_path == "project.toml":
                continue
            applicable = [
                rule for rule in compiled
                if any(path_matches(rel_path, pat) for pat in rule[2])
                and not any(path_matches(rel_path, pat) for pat in rule[3])
            ]
            if not applicable:
                continue
            text = read_text_file(root, rel_path)
            if not text:
                continue
            for lineno, line in enumerate(text.splitlines(), start=1):
                for rule_id, regex, _, _, message in applicable:
                    if regex.search(line):
                        errors.append(f"{rel_path}:{lineno} [{rule_id}]: {message}")
    if strict_bar:
        errors.extend(bar_lowering_findings(root))
    return errors


def _toml_str(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _toml_list(values: list[str]) -> str:
    return "[" + ", ".join(_toml_str(v) for v in values) + "]"


def _append_manifest(root: Path, lines: list[str]) -> None:
    manifest_path = root / "project.toml"
    updated = manifest_path.read_text(encoding="utf-8").rstrip("\n") + "\n" + "\n".join(lines) + "\n"
    try:
        tomllib.loads(updated)
    except tomllib.TOMLDecodeError as error:
        raise RepoctlError(f"refusing to write invalid TOML to project.toml: {error}") from error
    manifest_path.write_text(updated, encoding="utf-8")


def add_ban(
    root: Path,
    rule_id: str,
    pattern: str,
    message: str,
    paths: list[str] | None = None,
    allow: list[str] | None = None,
) -> list[str]:
    """Append a `[[guardrails.ban]]` rule to project.toml and scan for existing occurrences."""
    rid = rule_id.strip()
    if not rid or not pattern:
        raise RepoctlError("make guardrail needs ID and PATTERN (ban) or FROM and FORBID (boundary), plus MSG")
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", rid):
        raise RepoctlError(f"guardrail id {rule_id!r} must be lowercase kebab/snake case")
    if not message.strip():
        raise RepoctlError("guardrail ban requires a non-empty root-cause message")
    try:
        re.compile(pattern)
    except re.error as error:
        raise RepoctlError(f"invalid regex {pattern!r}: {error}") from error
    manifest = load_project(root)
    existing = manifest.get("guardrails", {}).get("ban", []) if isinstance(manifest.get("guardrails"), dict) else []
    if any(isinstance(item, dict) and item.get("id") == rid for item in existing):
        raise RepoctlError(f"guardrail ban id {rid!r} already exists in project.toml")
    lines = ["", "[[guardrails.ban]]", f"id = {_toml_str(rid)}", f"pattern = {_toml_str(pattern)}"]
    if paths:
        lines.append(f"paths = {_toml_list(paths)}")
    if allow:
        lines.append(f"allow = {_toml_list(allow)}")
    lines.append(f"message = {_toml_str(message.strip())}")
    _append_manifest(root, lines)
    hits = [f for f in ban_findings(root) if f"[{rid}]:" in f]
    report = [f"Added [[guardrails.ban]] '{rid}' to project.toml."]
    if hits:
        report.append(f"Existing occurrences to clean up ({len(hits)}):")
        report.extend(f"  - {hit}" for hit in hits[:25])
    else:
        report.append("Existing occurrences: 0 (clean).")
    return report


def add_boundary(
    root: Path,
    src: list[str],
    forbid: list[str],
    reason: str,
    allow: list[str] | None = None,
) -> list[str]:
    """Append an `[[architecture.rules]]` boundary to project.toml and scan for existing violations."""
    if not src or not forbid or not reason.strip():
        raise RepoctlError("architecture boundary requires FROM, FORBID, and MSG")
    from . import depgraph
    before = set(depgraph.boundary_findings(root))
    lines = [
        "",
        "[[architecture.rules]]",
        f"from = {_toml_list(src) if len(src) > 1 else _toml_str(src[0])}",
        f"forbid = {_toml_list(forbid) if len(forbid) > 1 else _toml_str(forbid[0])}",
    ]
    if allow:
        lines.append(f"allow = {_toml_list(allow)}")
    lines.append(f"reason = {_toml_str(reason.strip())}")
    _append_manifest(root, lines)
    hits = [f for f in depgraph.boundary_findings(root) if f not in before]
    report = ["Added [[architecture.rules]] boundary to project.toml."]
    if hits:
        report.append(f"Existing boundary violations to fix ({len(hits)}):")
        report.extend(f"  - {hit}" for hit in hits[:25])
    else:
        report.append("Existing boundary violations: 0 (clean).")
    return report


def add_from_args(root: Path, args: dict[str, str]) -> list[str]:
    """Dispatch `make guardrail`: FROM/FORBID add a boundary, otherwise ID/PATTERN add a ban."""
    split = lambda text: [p for p in text.replace(",", " ").split() if p]
    allow = split(args["allow"])
    if args["src"] or args["forbid"]:
        return add_boundary(root, split(args["src"]), split(args["forbid"]), args["msg"], allow=allow)
    return add_ban(root, args["id"], args["pattern"], args["msg"], paths=split(args["paths"]) or None, allow=allow)


def unused_capability_findings(root: Path, project: dict[str, object] | None = None, files: list[str] | None = None) -> list[str]:
    """Advisory: local skills or rules not declared in project.toml or referenced by any agent/doc."""
    manifest = project if project is not None else load_project(root)
    all_files = files if files is not None else repository_files(root)
    caps = manifest.get("capabilities", {}) if isinstance(manifest.get("capabilities"), dict) else {}
    declared_skills = set(caps.get("local_skills", [])) if isinstance(caps.get("local_skills"), list) else set()
    for entry in manifest.get("skills", []) if isinstance(manifest.get("skills"), list) else []:
        if isinstance(entry, dict) and isinstance(entry.get("package"), str):
            skill_name = package_skill(entry["package"])
            if skill_name:
                declared_skills.add(skill_name)

    corpus_paths = [
        p for p in all_files
        if p in {"AGENTS.md", "README.md"} or p.startswith(("docs/", ".agents/agents/", ".agents/packs/"))
    ]
    corpus = "\n".join(read_text_file(root, p) or "" for p in corpus_paths)
    findings: list[str] = []
    for path in sorted(all_files):
        if path.startswith(".agents/skills/") and path.endswith("/SKILL.md"):
            name = path.split("/")[2]
            if name not in declared_skills and name not in corpus:
                findings.append(
                    f".agents/skills/{name}: not in project.toml and not referenced in docs or roles — "
                    "wire it in or prune unused capabilities"
                )
        elif path.startswith(".agents/rules/") and path.endswith(".md"):
            name = Path(path).stem
            rule_text = read_text_file(root, path) or ""
            scope_match = re.search(r"(?m)^scope:\s*(.+)$", rule_text)
            active_scope = bool(
                scope_match
                and any(path_matches(f, pat) for pat in scope_match.group(1).split() for f in all_files)
            )
            if not active_scope and name not in corpus:
                findings.append(
                    f"{path}: rule has no matching scope and is not referenced in docs or roles — "
                    "add a live scope, convert to a check, or prune it"
                )
    return findings


def _added_lines_from_diff(diff_text: str) -> list[tuple[str, int, str]]:
    """Parse unified diff with -U0 into (path, new_line_number, added_content)."""
    added: list[tuple[str, int, str]] = []
    current_path = ""
    current_line = 0
    for raw in diff_text.splitlines():
        if raw.startswith("+++ b/"):
            current_path = raw[6:].strip()
            continue
        if raw.startswith("+++ "):
            current_path = ""
            continue
        if raw.startswith("@@ "):
            match = re.search(r"\+(\d+)", raw)
            current_line = int(match.group(1)) if match else 0
            continue
        if not current_path:
            continue
        if raw.startswith("+") and not raw.startswith("+++"):
            added.append((current_path, current_line, raw[1:]))
            current_line += 1
        elif raw.startswith(" "):
            current_line += 1
    return added


def bar_lowering_findings(root: Path, base: str | None = None) -> list[str]:
    """Scan newly added code lines on this branch for unexplained check-weakening shortcuts."""
    if not has_history(root):
        return []
    project = load_project(root)
    target_base = base or default_branch(project)
    merge_base = ""
    if base is None:
        merge_base = (git(root, "merge-base", "HEAD", f"origin/{target_base}") or "").strip()
    if not merge_base:
        merge_base = (git(root, "merge-base", "HEAD", target_base) or "").strip()
    diff_range = merge_base if merge_base else "HEAD"
    diff_text = git(root, "diff", "--no-color", "-U0", diff_range, timeout=30) or ""
    if not diff_text:
        return []

    findings: list[str] = []
    for path, lineno, content in _added_lines_from_diff(diff_text):
        if path in SKIP_SELF_PATHS or not path.endswith(CODE_EXTENSIONS):
            continue
        for label, pattern in (*SUPPRESSION_PATTERNS, *SKIP_TEST_PATTERNS, *SWALLOW_PATTERNS):
            if pattern.search(content):
                findings.append(
                    f"{path}:{lineno}: {label} added in diff — fix the root cause or append an explicit inline reason"
                )
                break
    return findings


def revert_rate_findings(root: Path, window: int = 200, max_rate: float = 0.03, min_reverts: int = 3) -> list[str]:
    """Advisory anti-slop signal: report when recent git history shows an elevated revert rate."""
    if not has_history(root):
        return []
    output = git(root, "log", f"-n{window}", "--no-merges", "--format=%s", timeout=30)
    if not output:
        return []
    subjects = [line.strip() for line in output.splitlines() if line.strip()]
    if not subjects:
        return []
    reverts = sum(1 for subject in subjects if REVERT_SUBJECT.match(subject))
    rate = reverts / len(subjects)
    if reverts >= min_reverts and rate > max_rate:
        return [
            f"revert rate is {rate:.1%} ({reverts} of last {len(subjects)} commits): "
            "turn recurring failure modes into [[guardrails.ban]], [[architecture.rules]], or regression tests"
        ]
    return []


def adr_ratio_findings(
    root: Path,
    project: dict[str, object] | None = None,
    files: list[str] | None = None,
    warn_ratio: int = 5000,
) -> list[str]:
    """Advisory judgment-density signal: production LOC per ADR for projects with product surfaces."""
    manifest = project if project is not None else load_project(root)
    product_surfaces = [
        surface for surface in declared_surfaces(manifest)
        if surface.get("status", "active") == "active" and surface.get("kind") != "template"
    ]
    if not product_surfaces:
        return []

    all_files = files if files is not None else repository_files(root)
    owned_by_id = surface_owned_paths(manifest)
    owned_prefixes: list[str] = []
    for surface in product_surfaces:
        label = str(surface.get("id", ""))
        owned_prefixes.extend(owned_by_id.get(label, []))

    loc = 0
    for rel_path in all_files:
        if not rel_path.endswith(CODE_EXTENSIONS) or TEST_PATH.search(rel_path):
            continue
        if not any(
            prefix in {"", "."}
            or rel_path == prefix
            or rel_path.startswith(prefix.rstrip("/") + "/")
            for prefix in owned_prefixes
        ):
            continue
        text = read_text_file(root, rel_path)
        if text:
            loc += sum(1 for line in text.splitlines() if line.strip())

    if loc < warn_ratio:
        return []
    adrs = sum(1 for rel_path in all_files if ADR_FILE.match(rel_path))
    if adrs == 0:
        return [
            f"{loc} product LOC with 0 ADRs in docs/adr/: record non-obvious, hard-to-reverse decisions "
            "(target ~500-1,000 LOC/ADR; never write ADRs for code that is obvious)"
        ]
    ratio = loc / adrs
    if ratio > warn_ratio:
        return [
            f"LOC/ADR ratio is {int(ratio):,} ({loc:,} product LOC / {adrs} ADRs; warn > {warn_ratio:,}): "
            "record non-obvious architectural trade-offs in docs/adr/ (skip obvious decisions)"
        ]
    return []
