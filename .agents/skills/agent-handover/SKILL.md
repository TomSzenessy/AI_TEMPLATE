---
name: agent-handover
description: Start, resume, catch up on, or conclude substantial cross-session work while preserving a concise, redacted handover, staleness triage, and a concrete next action.
---

# Agent handover

Use this skill when work may cross a session, branch, machine, model, or owner.
For a short self-contained change, use the normal issue and verification loop.

## Start or resume

1. Check directly for root `HANDOVER.md`; read it completely if present. A
   hooked host already printed it in the session brief (`make start` otherwise),
   and `.agent/checkpoint.md` holds the last pre-compaction snapshot.
2. Compare it with the current branch, working tree, manifest, and linked issue.
   Treat the working tree and current repository state as authoritative when
   they disagree. If resuming a branch or worktree older than a day, rebase onto
   the default branch and re-verify whether the issue still exists before editing.
3. Preserve unrelated uncommitted changes and secrets boundaries. Persist
   blockers, dependencies, and handoff state in issues or `HANDOVER.md` — chat
   history vanishes on compaction.

## Catch up on stale work (DROP vs CONTINUE)

When asked to catch up on an old branch, PR, or thread, fetch `origin` and check
live GitHub before editing:

- **DROP** only when evidence is clear (PR merged/closed, issue solved or
  obsoleted on default, or superseded by a teammate's further-along PR). Closing
  PRs/issues or posting a teammate handoff comment requires explicit owner
  authorization; if closing in favor of a teammate's *open* PR, leave the shared
  issue open. Clean up task-started processes/resources strictly by recorded
  handle (task ID, verified PID/command line, temp DB/branch name) — never kill
  by port, process name, or wildcard. Leave unrelated dirty edits untouched and
  note them.
- **CONTINUE** when still needed or borderline: check base-branch drift for
  conceptual conflicts (use [`pr-lifecycle`](../pr-lifecycle/SKILL.md) for open
  PR modernization), then present a 15-second plain-English brief:
  - **What this is:** one sentence on the problem and why it still matters.
  - **Where it's at:** PR/issue link, built state, rebase/rework status, and live CI/review state.
  - **What's left:** 1–3 bullets on actual blockers or remaining work.
  - **Next step:** one concrete action or decision, recommendation first.

## While working

Keep the handover limited to state another actor cannot reconstruct from Git:
current goal, decisions, validation, blockers, and the next concrete action.
Reference issues, commits, specs, and ADRs instead of copying them.

## Conclude or pause

1. Run `make handover` to create root `HANDOVER.md` from
   [`../../../docs/handoffs/TEMPLATE.md`](../../../docs/handoffs/TEMPLATE.md)
   with the git facts pre-filled (it never overwrites an existing one).
2. Update every section concisely and remove stale claims.
3. Use [`../../../docs/handoffs/TEMPLATE.md`](../../../docs/handoffs/TEMPLATE.md)
   for a committed cross-machine handoff, then add it to the docs index.
4. State in the final response whether the handover was updated and what remains.
