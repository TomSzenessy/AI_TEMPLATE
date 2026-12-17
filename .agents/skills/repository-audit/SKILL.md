---
name: repository-audit
description: "Whole-repository audit producing prioritized findings or GitHub issues without editing code. Use when asked to audit the repo or codebase, find bugs, dead code, redundancies, bottlenecks, or scalability, maintainability, security, privacy, or doc issues, or review everything and file issues without building."
---

# Repository audit

This skill is the host invocation adapter. Read the canonical procedure in
[`../../../docs/audit.md`](../../../docs/audit.md) before starting a broad
review.

Keep the skill invocation short:

1. State scope, exclusions, and whether GitHub issue filing is authorized.
2. Check recent `git log`/PRs and run the deterministic pre-pass
   (`make inventory`, `make garden`, `make graph`, surface rot finders).
3. Partition disjoint scopes across parallel read-only subagents, reconcile
   coverage against the inventory, deduplicate, and reproduce claims before
   ranking. Only the orchestrator files issues (via `make issue`).
4. Stop at the report or issue register — never silently implement the audit,
   and keep active security, secrets, and personal data on the private route.

Do not copy the protocol here; [`docs/audit.md`](../../../docs/audit.md) is its
single source of truth.
