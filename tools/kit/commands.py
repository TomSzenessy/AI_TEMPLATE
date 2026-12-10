"""The kit's commands, each declared once: its help line, `make help` group, and arguments.

`tools/repoctl.py` builds its parser from these declarations, and `make sync`
generates the Makefile's command block from them, so neither grows by hand.
A project adds its own command as a new file in `.agents/commands/`
(`make new KIND=command`), never by editing this one.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from . import ci, derive, localci, scaffold, session
from .core import (RepoctlError, check_failed, declared_surfaces, ensure_inside_root, is_placeholder,
                   load_project, read_text_file, repository_files, surface_owned_paths)
from .helptext import help_text
from .registry import KINDS, arg, command


def _require_self_heal(root: Path) -> None:
    """Run the blocking checks once; print what the project downgraded; raise on a real finding."""
    from .checkrun import Context, run_checks
    from .registry import blocking_reasons
    context = Context(root)
    errors, advisory = run_checks(root, blocking_only=True, context=context)
    # Safety exemptions stay visible in ordinary gates; other advisories stay in garden.
    _, visible = run_checks(root, blocking_only=False, context=context,
                            only=frozenset({"file-hygiene-allowed"}))
    for line in visible:
        print(f"advisory: {line}")
    downgraded = [item for item in advisory
                  if any(item.startswith(f"[{name}] ") for name in context.registry.check_overrides)]
    for line in downgraded:
        print(f"advisory (downgraded in project.toml [checks]): {line}")
    if errors:
        reasons = blocking_reasons(context.registry, errors)
        raise check_failed("self-healing", errors,
                           "\nWhy these block:\n  " + "\n  ".join(reasons) if reasons else "")


def _semantic_module():
    """The prunable semantic pack, or None once phased/final prune removed it (#169)."""
    try:
        from . import semantic
    except ImportError:
        return None
    return semantic


# --- Every session ---------------------------------------------------------------

@command("start", "Print the session brief: branch, handover, map, next step, what needs attention", group="session",
         usage="make start")
def start(root: Path, args) -> None:
    session.session_start(root)


@command("next", "The single next step toward a complete product", group="session", pack="product", usage="make next")
def next_step(root: Path, args) -> None:
    from .product import print_next
    print_next(root)


@command("where", "Find files, symbols, owning docs, indexed doc triggers, rules, capabilities, read-only resources, and past failures", group="session",
         usage='make where Q="login form"',
         args=(arg("query", nargs="+", var="Q", hint='Add what to look for: make where Q="login form"'),))
def where(root: Path, args) -> None:
    from .navigate import where as find
    hits = find(root, " ".join(args.query))
    print("\n".join(hits) if hits else "No match. Try fewer or different terms, or ask the scout role.")


@command("ui-review", "Screenshot the UI (phone/desktop, light/dark) for a judged review", group="session",
         pack="product", usage="make ui-review")
def ui_review(root: Path, args) -> int:
    from .uireview import run_review
    return run_review(root)


@command("finish", "Completion gate for this branch's change set (run by make done)", make=None)
def finish(root: Path, args) -> int:
    return session.finish(root)


@command("hook", "Run a host lifecycle hook (reads optional host JSON on stdin)", make=None, args=(
    arg("event", choices=list(session.HOOK_EVENTS)),
    arg("message_file", nargs="?", help="commit message file (commit-msg only)"),
))
def hook(root: Path, args) -> int:
    return session.run_hook(root, args.event, args.message_file)


# --- Extend the system -------------------------------------------------------------

@command("new", "Create any capability with valid metadata and wire it in", group="extend",
         usage=f'make new KIND={"|".join(KINDS)} NAME=x DESC="what; when"', args=(
    arg("--kind", required=True, choices=list(KINDS), var="KIND",
        hint=f"Choose what to create: make new KIND={'|'.join(KINDS)} NAME=my-name DESC=\"what it does; when to use it\""),
    arg("--name", required=True, var="NAME", hint="Name it: NAME=kebab-case-name"),
    arg("--description", required=True, var="DESC", hint='Describe it: DESC="what it does; when to use it"'),
    arg("--pack", default="", var="PACK", help="pack the capability belongs to (default: core, always on)"),
    arg("--group", default="operate", var="GROUP", help="docs index group (doc)"),
    arg("--covers", default="", var="COVERS", help="paths a doc describes or a rule applies to"),
    arg("--access", default="read-only", var="ACCESS", help="agent access"),
    arg("--tier", default="balanced", var="TIER", help="agent model tier"),
    arg("--force", action="store_true", var="FORCE", help="create despite a similar capability"),
))
def new(root: Path, args) -> None:
    for line in scaffold.create(root, args.kind, args.name, args.description, pack=args.pack, group=args.group,
                                covers=args.covers, access=args.access, tier=args.tier, force=args.force):
        print(line)


@command("similar", "Does a similar capability (any kind, any pack) already exist? Optional CODE=1 adds consent-gated semantic code results (#115)",
         group="extend", usage='make similar Q="release notes"',
         make=('$(if $(KIT_IN_CODE_INDEX)$(KIT_IN_CODE_STATUS),,$(if $(KIT_IN_Q),,$(error Describe the capability: make similar Q="draft release notes")))\n'
               '\t@$(REPOCTL) similar $(if $(filter 1 yes true,$(KIT_IN_CODE)),--code,) $(if $(filter 1 yes true,$(KIT_IN_CODE_INDEX)),--code-index,) '
               '$(if $(filter 1 yes true,$(KIT_IN_CODE_STATUS)),--code-status,) $(if $(filter 1 yes true,$(KIT_IN_CONSENT)),--consent,)'
               '$(if $(KIT_IN_Q), -- "$${KIT_IN_Q}",)'),
         args=(arg("description", nargs="*", var="Q", hint='Describe the capability: make similar Q="draft release notes"'),
               arg("--code", action="store_true", var="CODE",
                   hint='Also rank eligible source code (consent-gated, #115): make similar Q="..." CODE=1'),
               arg("--code-index", action="store_true", var="CODE_INDEX",
                   hint="Build the local code index (consent-gated): make similar CODE_INDEX=1"),
               arg("--code-status", action="store_true", var="CODE_STATUS",
                   hint="Show local index/consent status (no outbound): make similar CODE_STATUS=1"),
               arg("--consent", action="store_true", var="CONSENT",
                   hint="Confirm the code scope without a prompt (explicit owner consent): CONSENT=1"),))
def similar(root: Path, args) -> None:
    from .config import setting
    from .navigate import skill_overlap
    if args.code_index:
        semantic = _semantic_module()
        if semantic is None:
            print("semantic code index was pruned after setup (#169); lexical fallback only")
            return
        for line in semantic.build_index(root, consent=args.consent):
            print(line)
        return
    if args.code_status:
        semantic = _semantic_module()
        if semantic is None:
            print("semantic code search: pruned after setup (#169); lexical fallback only")
            return
        for line in semantic.status_lines(root):
            print(line)
        return
    matches = skill_overlap(root, " ".join(args.description))
    limit = float(setting(root, "overlap_limit"))
    for score, name, text in matches:
        print(f"{score:.2f}  {name}: {text}")
    if matches and matches[0][0] >= limit:
        print(f"Verdict: reuse or extend {matches[0][1]} (edit its file; make where Q=\"{matches[0][1].split(':', 1)[1]}\").")
    elif matches and matches[0][0] >= limit / 2:
        print(f"Verdict: read {matches[0][1]} first; extend it if it covers the need, otherwise create a new one with make new.")
    else:
        print("Verdict: nothing similar here. Outside capabilities: ask the skill-scout role (docs/skills.md); "
              'then make new KIND=<kind> NAME=... DESC="...; ..."')
    if args.code:
        semantic = _semantic_module()
        if semantic is None:
            print("lexical code matches (semantic unavailable: pruned after setup, #169; "
                  "capability matches above still apply):")
            return
        query = " ".join(args.description)
        if query.startswith("Q="):
            query = query[2:]
        code_matches, reasons = semantic.code_matches(root, query, consent=args.consent)
        if reasons:
            print(f"lexical code matches (semantic unavailable: {'; '.join(reasons)}):")
        else:
            print("semantic code matches:")
        for score, label, snippet in code_matches:
            print(f"{score:.2f}  {label}: {snippet}")


@command("capabilities", "Every capability by kind and pack, plus tools, agent hosts, and MCP routes", group="extend",
         usage="make capabilities")
def capabilities(root: Path, args) -> None:
    from .capabilities import print_capabilities
    print_capabilities(root)


# --- When needed ---------------------------------------------------------------------

@command("risk", "How much ceremony this change needs (low, normal, high)", group="when-needed", usage="make risk",
         args=(arg("--base"),))
def risk(root: Path, args) -> None:
    from .risk import print_risk
    print_risk(root, args.base)


@command("kit-report", "Draft kit feedback locally for owner review, or record why it is local",
         group="when-needed", usage='make kit-report TITLE="..." BODY=path TYPE=... PRIORITY=... TOPIC=... | REASON="..."',  # drafts only
         args=(
    arg("--title", var="TITLE"),
    arg("--body-file", type=Path, var="BODY"),
    arg("--type", var="TYPE"),
    arg("--priority", var="PRIORITY"),
    arg("--topic", var="TOPIC"),
    arg("--reason", var="REASON", help="the change is project-specific: record why instead of reporting it"),
    arg("--upstream", var="UPSTREAM", help="draft a local report for this upstream record's repository (never filed)"),
))
def kit_report(root: Path, args) -> None:
    from .kitreport import report
    print(report(root, args))


@command("upstream", "List pinned upstream records, print commit-pinned raw URLs for one, or CHECK=1 compare pins with the remote (network)",
         group="when-needed", usage="make upstream [ID=<id>] [CHECK=1]",
         args=(arg("--id", var="ID"),
               arg("--check", action="store_true", var="CHECK", help="compare pins with the remote (network)")))
def upstream_command(root: Path, args) -> None:
    from . import upstream
    for line in (upstream.check_lines(root, args.id) if args.check else upstream.list_lines(root, args.id)):
        print(line)


@command("kit-publish", "File a reviewed kit-report draft on the template repository (the owner's step)",
         group="when-needed", usage='make kit-publish TITLE="..." BODY=.agent/kit-reports/<draft>.md TYPE=... PRIORITY=... TOPIC=...',
         args=(
    arg("--title", var="TITLE"),
    arg("--body-file", type=Path, var="BODY"),
    arg("--type", var="TYPE"),
    arg("--priority", var="PRIORITY"),
    arg("--topic", var="TOPIC"),
))
def kit_publish(root: Path, args) -> None:
    from .kitreport import publish
    print(publish(root, args))


@command("ci-status", "The CI result of what you pushed: green, red, pending, or why it cannot tell", group="when-needed",
         usage="make ci-status")
def ci_status(root: Path, args) -> int:
    from .cistatus import ci_status as status
    state, detail = status(root)
    print(f"{state}: {detail}")
    note = localci.evidence_note(root)
    if note:
        print(note)
    return 1 if state == "red" else 0


@command("ci-local", "Run locally reproducible workflow jobs on this exact tree (reuses clean-tree passes; FRESH=1 reruns)", group="when-needed",
         usage='make ci-local [GROUP="verify"] [CHANGED=1] [FRESH=1] [CHECK=1|LIST=1|PLAN=1|BLESS=1] [ALLOW_SKIP=1] [SLOW=1] [DIRTY=1]',
         args=(
    arg("--group", default="", var="GROUP",
        help="only these groups (space- or comma-separated); default runs every mapped job"),
    arg("--changed", action="store_true", var="CHANGED", help="run only jobs whose paths match this branch's diff (fast loop)"),
    arg("--fresh", action="store_true", var="FRESH", help="ignore cached clean-tree passes and rerun selected jobs"),
    arg("--check", action="store_true", var="CHECK", help="validate the manifest against the workflows; run nothing"),
    arg("--list", action="store_true", dest="list_jobs", var="LIST", help="print the plan without running"),
    arg("--plan", action="store_true", dest="plan_only", var="PLAN", help="print the plan and each job's resolved state"),
    arg("--bless", action="store_true", var="BLESS", help="refresh reviewed digests after re-reading the workflow diff"),
    arg("--allow-skip", action="store_true", var="ALLOW_SKIP", help="accept skips (exit 0 instead of 3)"),
    arg("--slow", action="store_true", var="SLOW", help="run jobs marked slow (also CI_LOCAL_SLOW=1)"),
    arg("--dirty", action="store_true", var="DIRTY", help="allow a dirty tree (the run is recorded as unverified)"),
    arg("--guard", action="store_true", help="pre-push policy: read the last run, never execute jobs"),
    arg("--record-pass", default="", help="record a clean-tree job pass (workflow:job) into tree-cache"),
))
def ci_local(root: Path, args) -> int:
    return localci.run(root, localci.Options(
        group=args.group, check=args.check, list_jobs=args.list_jobs, plan_only=args.plan_only,
        bless=args.bless, allow_skip=args.allow_skip, slow=args.slow, dirty=args.dirty,
        guard=args.guard, fresh=args.fresh, changed=args.changed, record_pass=args.record_pass))


@command("graph", "Show the module dependency graph, blast radius for TARGET, or a Mermaid diagram (FORMAT=mermaid)",
         group="when-needed", usage='make graph [TARGET="src/core"] [FORMAT=text|mermaid]',
         args=(
    arg("--target", default="", var="TARGET", help="file or directory to inspect imports and reverse importers (blast radius)"),
    arg("--format", default="text", choices=["text", "mermaid"], var="FORMAT", help="output format: text or mermaid"),
))
def graph_command(root: Path, args) -> None:
    from .depgraph import render_graph
    print(render_graph(root, target=args.target, fmt=args.format))


@command("guardrail", "Turn a correction into a [[guardrails.ban]] or [[architecture.rules]] check and scan existing code",
         group="extend", usage='make guardrail ID=x PATTERN="..." MSG="..." [PATHS=...] [ALLOW=...] | FROM=... FORBID=... MSG=...',
         args=(
    arg("--id", default="", var="ID", help="ban rule id (lowercase kebab/snake)"),
    arg("--pattern", default="", var="PATTERN", help="regex to ban"),
    arg("--paths", default="", var="PATHS", help="comma/space globs for ban scope"),
    arg("--from", dest="src", default="", var="FROM", help="source layer glob(s) for boundary rule"),
    arg("--forbid", default="", var="FORBID", help="forbidden target layer glob(s)"),
    arg("--allow", default="", var="ALLOW", help="optional bridge/exemption glob(s)"),
    arg("--msg", required=True, var="MSG", hint='Add root-cause fix message: MSG="Use X instead"'),
))
def guardrail_command(root: Path, args) -> None:
    from .guardrails import add_from_args
    lines = add_from_args(root, {"id": args.id, "pattern": args.pattern, "paths": args.paths, "src": args.src,
                                 "forbid": args.forbid, "allow": args.allow, "msg": args.msg})
    print("\n".join(lines))


@command("rebase-check", "Compare branch with default, flag overlapping files, and optionally rebase (APPLY=1)",
         group="when-needed", usage="make rebase-check [APPLY=1]",
         args=(arg("--apply", action="store_true", var="APPLY", help="rebase clean tree onto default branch"),))
def rebase_check_command(root: Path, args) -> int:
    from .gitsync import rebase_check
    code, message = rebase_check(root, apply=args.apply)
    print(message)
    return code


@command("ci-doctor", "Show the tools each local CI job needs, the detected versions, and the declared minimums",
         group="when-needed", usage="make ci-doctor")
def ci_doctor(root: Path, args) -> int:
    return localci.doctor(root)


@command("pull-first", "Before a run others rely on: refuse a dirty or unpushed tree, pull new commits (exit 3: restart)",
         group="when-needed", usage="make pull-first [CHECK_ONLY=1]",
         args=(arg("--check-only", action="store_true", var="CHECK_ONLY", help="report, never pull"),))
def pull_first(root: Path, args) -> int:
    from .gitsync import pull_first as pull
    code, message = pull(root, check_only=args.check_only)
    print(message)
    return code


@command("ready", "Merge the default branch, run make done once, push once, then mark the PR ready",
         group="when-needed", usage="make ready")
def ready(root: Path, args) -> int:
    from .prflow import ready as finish_branch
    code, message = finish_branch(root)
    print(message)
    return code


@command("integrate", "Merge finished branches into one gated branch and open one PR carrying every Fixes #N",
         group="when-needed", usage='make integrate BRANCHES="feature/a feature/b"',
         args=(arg("--branches", required=True, var="BRANCHES",
                   hint='Name the branches: make integrate BRANCHES="feature/a feature/b"'),))
def integrate(root: Path, args) -> int:
    from .prflow import integrate as integrate_branches
    code, message = integrate_branches(root, args.branches.replace(",", " ").split())
    print(message)
    return code


@command("handover", "Write HANDOVER.md before pausing (git facts pre-filled)", group="when-needed", usage="make handover")
def handover(root: Path, args) -> None:
    print(session.write_handover(root))


@command("map", "One-screen repository map", group="when-needed", usage="make map")
def repository_map(root: Path, args) -> None:
    from .navigate import print_map
    print_map(root)


@command("garden", "Full rot report: every check, advisory ones included", group="when-needed", usage="make garden",
         args=(arg("--output", type=Path, help="also write the Markdown report to this path"),))
def garden(root: Path, args) -> int:
    from .garden import garden_report
    report, status = garden_report(root)
    print(report, end="")
    if args.output:
        args.output.write_text(report, encoding="utf-8")
    return status


@command("sync", "Regenerate derived files after editing their sources", group="when-needed", usage="make sync",
         args=(arg("--check", action="store_true", help="report drift without writing"),))
def sync(root: Path, args) -> None:
    if args.check:
        drift = derive.drift(root)
        if drift:
            raise RepoctlError("derived content drift:\n- " + "\n- ".join(drift))
        print("Derived files match their sources.")
    else:
        changed = derive.sync(root)
        print("\n".join(changed) if changed else "Derived files already up to date.")


@command("issue", "Validate and file a duplicate-aware issue (or Local-WAL drafts)", group="when-needed",
         usage='make issue BODY=path TITLE="..." TYPE=... PRIORITY=... AREA=... TOPIC=...', args=(
    arg("--wal", var="WAL", help="file Local-WAL drafts instead: an id such as Local-WAL-002, or all"),
    arg("--title", var="TITLE"),
    arg("--body-file", type=Path, var="BODY"),
    arg("--type", var="TYPE"),
    arg("--priority", var="PRIORITY"),
    arg("--area", var="AREA"),
    arg("--topic", var="TOPIC"),
    arg("--status", default="triage", var="STATUS"),
    arg("--surface", var="SURFACE"),
    arg("--gate", var="GATE"),
    arg("--public-reviewed", action="store_true", var="PUBLIC_REVIEWED",
        help="confirm the body is reviewed and safe for public filing"),
    arg("--review-evidence", var="REVIEW_EVIDENCE", help="repository-relative reviewed disclosure record"),
))
def issue(root: Path, args) -> int | None:
    from .issues import file_issue, file_local_wal
    if args.wal:
        return file_local_wal(root, args.wal, args.public_reviewed, args.review_evidence)
    missing = [flag for flag in ("title", "body_file", "type", "priority", "area", "topic") if not getattr(args, flag)]
    if missing:
        raise RepoctlError("issue needs " + ", ".join("--" + flag.replace("_", "-") for flag in missing) + " (or --wal)")
    file_issue(root, args.title, args.body_file, args.type, args.priority, args.area, args.topic,
                               args.status, args.surface, args.gate, args.public_reviewed, args.review_evidence)
    return None


@command("review-packet", "Print a fresh-agent critic brief for an issue", group="when-needed",
         usage="make review-packet ISSUE_FILE=path",
         args=(arg("--issue-file", type=Path, required=True, var="ISSUE_FILE", hint="Name the issue: ISSUE_FILE=path"),))
def review_packet(root: Path, args) -> None:
    from .issues import print_review_packet
    print_review_packet(root, args.issue_file)


@command("incident", "Create a private incident regression record", group="when-needed",
         usage='make incident TITLE="..." SUMMARY="..."', args=(
    arg("--title", required=True, var="TITLE", hint='Title it: make incident TITLE="..." SUMMARY="..."'),
    arg("--summary", required=True, var="SUMMARY", hint='Summarize it: SUMMARY="..."'),
    arg("--public-safe", action="store_true", var="PUBLIC_SAFE",
        help="promote a redacted incident into the tracked docs/incidents register"),
    arg("--review-evidence", var="REVIEW_EVIDENCE"),
))
def incident(root: Path, args) -> None:
    from .issues import create_incident
    create_incident(root, args.title, args.summary, args.public_safe, args.review_evidence)


# --- Project setup and maintenance --------------------------------------------------

@command("init", "Turn the template into your project", group="setup",
          usage="make init NAME=my-project KIND=web [OWNER=you] [--answers file] [--guided] [--consent] [--reshape]",
          args=(
    arg("--name", required=True, var="NAME", hint="Name the project: make init NAME=my-project KIND=web"),
    arg("--kind", required=True, var="KIND", help="lowercase kebab-case project kind",
        hint="Give its kind: make init NAME=my-project KIND=web"),
    arg("--owner", var="OWNER", help="accountable owner handle or team (replaces the project-owner placeholder)"),
    arg("--answers", var="ANSWERS", help="guided intake: JSON answers file (- reads stdin)"),
    arg("--guided", action="store_true", var="GUIDED", help="ask the intake questions in the terminal"),
    arg("--consent", action="store_true", var="CONSENT", help="explicitly consent to applying the plan now"),
    arg("--reshape", action="store_true", var="RESHAPE", help="explicitly reshape accepted records too"),
))
def init(root: Path, args) -> None:
    try:
        from .bootstrap import initialize_project
        from .guided import answers_from_json, ask_terminal, guided_init
    except ImportError as error:  # phased/final prune already removed the setup modules (#169)
        raise RepoctlError("make init was pruned after setup completed (#169): identity init already ran; "
                           "restore tools/kit/bootstrap.py and tools/kit/guided.py from the template to re-init") from error
    # Identity init is always first and unattended; guided intake (#110) collects
    # answers only after it and applies nothing without explicit consent.
    initialize_project(root, args.name, args.kind, args.owner)
    answers, consent, reshape = None, args.consent, args.reshape
    if args.guided:
        result = ask_terminal(root)
        if result is None:
            print("Cancelled: identity init stands; no intake was applied.")
            return
        if result is False:
            print("Declined: identity init stands; no intake was applied.")
            return
        answers, consent = result, True
    if args.answers:
        text = sys.stdin.read() if args.answers == "-" else Path(args.answers).read_text(encoding="utf-8")
        payload = answers_from_json(text)
        answers = payload["answers"]
        # answers_from_json already validated consent/reshape as real booleans, so
        # there is no truthiness coercion here: a typed string would have raised above.
        consent = consent or payload.get("consent", False)
        reshape = reshape or payload.get("reshape", False)
    if answers is not None:
        print(guided_init(root, answers, consent=consent, reshape=reshape))


@command("adopt", "Bring this kit into an existing repository (--root) without overwriting it", group="setup",
         usage="make -f <kit>/Makefile adopt NAME=x KIND=web OWNER=you",
         make=('$(if $(KIT_IN_NAME),,$(error Name the project: make -f <kit>/Makefile adopt NAME=my-app KIND=web OWNER=you; '
               'if the kit path is not found add KIT_DIR=<kit>))\n'
               '\t$(if $(shell test -f "$(KIT_DIR)/tools/repoctl.py" && echo ok),,$(error KIT_DIR is not a kit checkout: '
               'pass KIT_DIR=<kit> (the directory holding tools/repoctl.py)))\n'
               '\t$(PYTHON) "$${KIT_DIR}/tools/repoctl.py" --root "$(CURDIR)" adopt --from "$${KIT_DIR}" --name "$${KIT_IN_NAME}" '
               '--kind "$${KIT_IN_KIND}" $(if $(KIT_IN_OWNER),--owner "$${KIT_IN_OWNER}",)'),
         args=(
    arg("--from", dest="kit", type=Path, required=True, help="the kit (template) checkout"),
    arg("--name", required=True),
    arg("--kind", required=True),
    arg("--owner"),
))
def adopt(root: Path, args) -> None:
    try:
        from .adopt import adopt as run_adopt
    except ImportError as error:  # phased/final prune already removed it (#169)
        raise RepoctlError("make adopt was pruned after adoption completed (#169); run it from an unpruned "
                           "template checkout: make -f <template>/Makefile adopt NAME=x KIND=web OWNER=you") from error
    run_adopt(root, args.kit, args.name, args.kind, args.owner)


@command("kit-update", "Pull template fixes into this project (keeps your changes)", group="setup",
         usage="make kit-update [KIT=<template checkout>] [KIT_REF=<sha>]",
         args=(arg("--kit", var="KIT", help="template checkout (default: clone [template].source)"),
               arg("--ref", var="KIT_REF", help="pin the update to this template commit (default: its HEAD)")))
def kit_update(root: Path, args) -> int:
    from .kitupdate import update_from_source
    return update_from_source(root, args.kit, args.ref)


def _prune_patterns(project: dict[str, object]) -> list[str]:
    template = project.get("template", {})
    patterns = list(template.get("prune", [])) if isinstance(template, dict) else []
    return [p for p in patterns if isinstance(p, str) and p.strip()]


def _prune_matched(root: Path, patterns: list[str]) -> list[str]:
    """[template].prune globs resolved against this project's files (tracked or walked)."""
    from .gitinfo import path_matches
    files = set(repository_files(root))
    for pattern in patterns:  # a literal path exists even when git ignores it
        if not any(mark in pattern for mark in "*?[") and (root / pattern).is_file():
            files.add(pattern)
    return sorted(path for path in files if any(path_matches(path, pattern) for pattern in patterns))


def _prune_preflight(root: Path, project: dict[str, object], matched: list[str]) -> list[str]:
    """Setup-verified failures (#169): identity, accepted vision/stack, no pending setup
    state, no surface-owned files in the set, clean tree, and the blocking kit checks
    (`check`'s list via checkrun, advisory prints aside)."""
    failures: list[str] = []
    name = project.get("name")
    if not isinstance(name, str) or name == "REPLACE_WITH_PROJECT_NAME" or is_placeholder(name):
        failures.append("project identity not established: project.toml name is still the template placeholder")
    owners = project.get("owners", [])
    if (not isinstance(owners, list) or not owners
            or any(not isinstance(owner, str) or is_placeholder(owner) or owner == "project-owner" for owner in owners)):
        failures.append('owners still default: set owners = ["<handle>"] in project.toml')
    from .structure import check_vision, is_template
    if is_template(project):
        failures.append("this checkout is the template itself; prune-setup is for adopted projects")
    try:
        check_vision(root, project, enforce=True)
    except RepoctlError as error:
        failures.append(f"vision/stack not accepted: {error}")
    if any(surface.get("id") == "template-bootstrap" for surface in declared_surfaces(project)):
        failures.append("bootstrap incomplete: the template-bootstrap surface is still declared in project.toml")
    if (root / ".agent" / "guided.lock").exists():  # guided.LOCK in guided.py (prunable; never import it here)
        failures.append("guided intake pending: .agent/guided.lock is present (an apply is running or was interrupted)")
    owned = {str(path).strip("/") for paths in surface_owned_paths(project).values() for path in paths} - {"", "."}
    guarded = [path for path in matched if any(path == owner or path.startswith(owner + "/") for owner in owned)]
    if guarded:
        failures.append(f"[template].prune would delete {len(guarded)} surface-owned file(s): {', '.join(guarded[:5])}")
    if "tools/kit/scaffold.py" in matched:
        failures.append("tools/kit/scaffold.py must never be pruned (`make new` needs it); remove it from [template].prune")
    from .gitinfo import changed_paths, is_repository
    if is_repository(root) and (changed := changed_paths(root)):
        failures.append(f"dirty git tree ({len(changed)} changed path(s)); commit or stash first: {', '.join(changed[:5])}")
    if not any(f.startswith(("project identity", "owners still", "this checkout", "vision/stack", "bootstrap incomplete"))
               for f in failures):
        from .checkrun import run_checks
        errors, _ = run_checks(root, blocking_only=True)
        failures.extend(f"blocking kit check: {error}" for error in errors)
    return failures


def _run_prune_setup(root: Path, *, dry_run: bool) -> list[str]:
    """The audited final prune (#169): refuse until setup verifies, else remove exactly [template].prune.

    Lives in commands.py (never pruned) so rerunning `make prune-setup` after a
    successful prune reports already-pruned instead of failing on a missing module."""
    project = load_project(root)
    patterns = _prune_patterns(project)
    matched = _prune_matched(root, patterns)
    counts = {path: len((root / path).read_text(encoding="utf-8", errors="replace").splitlines()) for path in matched}
    total = sum(counts.values())
    if not matched:
        where = "([template].prune is empty; phased self-prune/init removed the rest)" if not patterns else \
            f"({len(patterns)} [template].prune pattern(s) checked, none remain)"
        return [f"prune-setup: already pruned; nothing to remove {where}"]
    failures = _prune_preflight(root, project, matched)
    if dry_run:
        lines = [f"prune-setup dry-run: would remove {len(matched)} file(s), {total} lines ([template].prune):"]
        lines += [f"  would remove: {path} ({counts[path]} lines)" for path in matched]
        if failures:
            lines.append("preflight failures (a real run would refuse, removing nothing):")
            lines += [f"  - {failure}" for failure in failures]
        lines.append("dry-run: nothing removed")
        return lines
    if failures:
        raise RepoctlError("prune-setup refused: setup is not verified complete (#169):\n- " + "\n- ".join(failures))
    from .kitlock import forget_pruned, localize_text
    removed = set(matched)
    for path in matched:
        (root / path).unlink()
    template = project.get("template", {})
    source = str(template.get("source", "")).rstrip("/") if isinstance(template, dict) else ""
    localized = []
    for relative in repository_files(root):
        if not relative.endswith(".md") or relative in removed:
            continue
        text = read_text_file(root, relative)
        if text is None:
            continue
        updated = localize_text(relative, text, removed, patterns, source)
        if updated != text:
            (root / relative).write_text(updated, encoding="utf-8")
            localized.append(relative)
    forgotten = forget_pruned(root, removed)
    lines = [f"prune-setup: removed {len(matched)} file(s), {total} lines:"]
    lines += [f"  removed: {path} ({counts[path]} lines)" for path in matched]
    if localized:
        lines.append(f"localized {len(localized)} Markdown file(s) (links/covers now point at pruned material's source): "
                     + ", ".join(localized))
    if forgotten:
        lines.append(f"forgot {len(forgotten)} pruned path(s) from tools/kit-lock.json")
    lines.append("kept: tools/kit/scaffold.py (`make new` needs it) and every non-prune file; rerunning reports already pruned")
    return lines


@command("prune-setup", "Remove setup-only kit modules once setup is verified complete; audited final prune (#169)",
         group="setup", usage="make prune-setup [DRY_RUN=1]",
         args=(arg("--dry-run", action="store_true", var="DRY_RUN", help="list what would be removed; delete nothing"),))
def prune_setup_command(root: Path, args) -> None:
    for line in _run_prune_setup(root, dry_run=args.dry_run):
        print(line)


@command("check", "Every blocking check of the enabled packs", group="setup", usage="make check")
def check(root: Path, args) -> None:
    _require_self_heal(root)
    vision = load_project(root).get("vision")
    if isinstance(vision, dict) and vision.get("status") != "accepted":
        print("Vision intake is pending; complete VISION.md and docs/STACK-DECISION.md before declaring readiness.")
    print("Repository structure is coherent.")


@command("verify", "Run every active surface's declared verification (make verify adds tests and doctor)", make=None)
def verify(root: Path, args) -> None:
    from .structure import run_verification
    _require_self_heal(root)
    run_verification(root)


@command("doctor", "Check initialization and the readiness of the declared phase", group="setup", usage="make doctor",
         args=(arg("--checks-done", action="store_true",
                   help="the blocking checks already ran in this gate (make verify); do not run them again"),))
def doctor(root: Path, args) -> None:
    from .launch import check_readiness
    check_readiness(root, checks_done=args.checks_done)


@command("readiness", "Enforce public-launch evidence gates", group="setup", usage="make readiness")
def readiness(root: Path, args) -> None:
    from .launch import check_readiness_gate
    check_readiness_gate(root)


@command("inventory", "Show detected and declared product surfaces", group="setup", usage="make inventory")
def inventory(root: Path, args) -> None:
    from .structure import print_inventory
    print_inventory(root)


@command("resources", "Show the validated read-only resource router", group="setup", usage="make resources")
def resources(root: Path, args) -> None:
    from .skills import print_resources
    print_resources(root)


@command("skill-digest", "Hash a reviewed skill directory for provenance", group="setup",
         usage="make skill-digest SKILL_PATH=.agents/skills/name",
         args=(arg("path", type=Path, var="SKILL_PATH", hint="Name the skill: SKILL_PATH=.agents/skills/name"),))
def skill_digest(root: Path, args) -> None:
    from .skills import directory_digest
    skill_path = ensure_inside_root(root, root / args.path, "skill directory")
    if not skill_path.is_dir():
        raise RepoctlError("skill-digest path must be a directory")
    print(directory_digest(skill_path))


@command("validate-issue", "Validate a canonical issue body", group="setup", usage="make validate BODY=path", target="validate",
         args=(
    arg("--body-file", type=Path, required=True, var="BODY", hint="Name the body: BODY=path"),
    arg("--status", default="triage", var="STATUS"),
))
def validate_issue(root: Path, args) -> None:
    from .issues import validate_issue_file
    validate_issue_file(root, args.body_file, args.status)
    print("Issue body contract passed.")


@command("labels", "Create or update the canonical GitHub issue labels", group="setup", usage="make labels",
         args=(arg("--sync", action="store_true", help="create/update registry labels"),), make_extra="--sync")
def labels(root: Path, args) -> None:
    from .github import sync_issue_labels
    if not args.sync:
        raise RepoctlError("labels currently requires --sync")
    sync_issue_labels(root)


@command("github-sync", "Apply project.toml description, topics, and template flag to GitHub", group="setup",
         usage="make github-sync")
def github_sync(root: Path, args) -> None:
    from .github import sync_repository_metadata
    applied = sync_repository_metadata(root)
    print("Applied: " + " ".join(applied) if applied else "GitHub metadata already matches project.toml.")


@command("ci", "Run a CI check (the same tested code GitHub Actions runs)", make=None,
         args=(arg("check", choices=["pr-reference", "issue-contract", "gate", "tree-reuse"]),))
def run_ci(root: Path, args) -> None:
    if args.check == "tree-reuse":
        from .ci import tree_reuse
        project = load_project(root)
        repository = project.get("repository", {}).get("github", "") if isinstance(project.get("repository"), dict) else ""
        print(tree_reuse(root, str(repository or os.environ.get("GITHUB_REPOSITORY", ""))))
        return
    runner = {"pr-reference": ci.run_pr_reference, "issue-contract": ci.run_issue_contract, "gate": ci.run_gate}[args.check]
    print(runner(root))


@command("eval", "Fresh-agent navigation benchmark (cheap model by default)", group="setup", pack="measure",
         usage="make eval AGENT=claude [MODEL=haiku]", args=(
    arg("--host", default="claude", var="AGENT"),
    arg("--tasks", var="TASKS", help="comma-separated task ids"),
    arg("--timeout", type=int, default=300),
    arg("--model", var="MODEL", help="model for hosts that accept one (default: [kit].eval_model for claude)"),
))
def run_eval(root: Path, args) -> int:
    try:
        from .evals import run_evals
    except ImportError as error:  # final prune removed the measure pack (#169)
        raise RepoctlError("make eval was pruned after setup completed (#169); restore tools/kit/evals.py "
                           "from the template to run evals") from error
    return run_evals(root, args.host, args.tasks, args.timeout, args.model)


@command("trial", "Build trial: an agent builds a product from a request; friction report", group="setup",
         pack="measure", usage="make trial NAME=<request> [MODEL=sonnet] [BUDGET=25]", args=(
    arg("id", var="NAME", hint="Name a request in .agents/trials/: make trial NAME=waypoint"),
    arg("--model", default="sonnet", var="MODEL"),
    arg("--budget", type=float, var="BUDGET", help="spend cap in USD (default: the request's budget_usd)"),
    arg("--dir", help="project directory (default: a new temporary directory)"),
    arg("--analyze", metavar="TRANSCRIPT", help="only report on an existing stream-json transcript"),
    arg("--project", help="with --analyze: the project directory the run used"),
))
def trial(root: Path, args) -> int:
    try:
        from .trial import analyze_existing, run_trial
    except ImportError as error:  # final prune removed the measure pack (#169)
        raise RepoctlError("make trial was pruned after setup completed (#169); restore tools/kit/trial.py "
                           "from the template to run trials") from error
    if args.analyze:
        if not args.project:
            raise RepoctlError("--analyze needs --project (the directory the run built in)")
        return analyze_existing(root, args.id, args.analyze, args.project, args.model)
    return run_trial(root, args.id, args.model, args.budget, args.dir)


@command("help", "List the make commands by when you need them", make="", usage="make help")
def show_help(root: Path, args) -> None:
    from .registry import Registry
    print(help_text(Registry(root)))
