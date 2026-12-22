# Third-party notices

This repository vendors and adapts material from
[Jakeschincariol/replica-skill](https://github.com/Jakeschincariol/replica-skill),
used under the MIT License below. The pinned upstream revision is
`77c9436fb3d18c3d58169efb8caf4fe906b0dc51` ("The Replica skill: 11 Claude
skills, v1.0"). Reviewed and adapted 2026-10-06 under issue #3.

## What was adapted

| Upstream | Local | Adaptation |
| --- | --- | --- |
| `replica-recon/` (SKILL.md, `recon-map.md`, `features.csv`) | [`product-recon`](./.agents/skills/product-recon/) | Generalized from app cloning to studying any reference product; artifact root `replica/` → `reference/`; pack-chain references retargeted. |
| `replica-diff/` (SKILL.md, `parity.py`, `imgdiff.py`) | [`parity-check`](./.agents/skills/parity-check/) | Same generalization; three malformed-input defects hardened (short IHDR chunk and zero-width PNG in `imgdiff.py`, ragged CSV rows in `parity.py`); the tools' CLI contracts keep their documented exit codes. |
| `replica-design/` (SKILL.md, `contrast.py`, `tokens.json`) | [`design-tokens`](./.agents/skills/design-tokens/) | Same generalization; `contrast.py` unchanged apart from attribution and path examples. |
| `replica-entrepreneur/` (SKILL.md, `reviews.py`, `themes.json`) | [`review-mining`](./.agents/skills/review-mining/) | Same generalization; ragged-CSV row handling hardened in `reviews.py`. |
| `replica-brand/` (SKILL.md, `sweep.py`) | [`brand-sweep`](./.agents/skills/brand-sweep/) | Naming/checklist and sweep parts kept; logo/voice/palette brief trimmed to what the template needs; `sweep.py`'s `--include-replica` flag generalized to `--include-reference`. |

Upstream material not adopted here, reviewed and declined for this template:
`replica-architect`, `replica-build`, `replica-backend`, `replica-test`,
`replica-launch`, `replica-deploy`, and `listing.py` with `listing.example.json`
(store-listing linter, coupled to App Store/Google Play metadata). Reasons are
recorded in [`docs/skills.md`](./docs/skills.md). Upstream `tests/test_repo.py`
(pack-shape checks) and the listing half of `tests/test_contrast_listing.py`
were dropped with the tools they cover.

Test suites in `.agents/skills/*/tests/` are adapted from upstream `tests/`
with regression tests added for the hardened defects. Files adapted for this
repository carry SPDX headers identifying the upstream source and revision.


## Workflow material distilled from public skill collections

Initial review 2026-10-13 under issue #100. Later reviews are dated in
`resources.toml`. Ideas were merged by trigger and rewritten in
this repository's voice, so no local file is a copy of an upstream file.
Local skills carry no per-file notices; this section is the single record.

| Upstream (pinned revision) | License | Local owners it shaped |
| --- | --- | --- |
| [openai/plugins](https://github.com/openai/plugins) `9eb71b6` | Mixed, see [scope](#openai-plugin-examples) | `meeting-intake`, `plan-and-build`, `ux-quality`, `systematic-debugging`, `pitch-from-evidence`, `metric-diagnostics` |
| [obra/superpowers](https://github.com/obra/superpowers) `bb92a77` | MIT, (c) 2025 Jesse Vincent | `plan-and-build`, `systematic-debugging`, `review-practice`, `docs/skills.md` |
| [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) `aeac41d` | MIT, (c) 2025 Addy Osmani | `plan-and-build`, `systematic-debugging`, `review-practice`, `stack-foundation`, `docs/engineering.md`, `docs/security.md`, `docs/verification.md`, `docs/resources.md`, `docs/adr/README.md` |
| [addyosmani/web-quality-skills](https://github.com/addyosmani/web-quality-skills) `afa8da9` | MIT, (c) 2026 Addy Osmani | `web-quality` |
| [JuliusBrussee/caveman](https://github.com/JuliusBrussee/caveman) `d262ab3` | Apache-2.0, Copyright 2026 Julius Brussee (upstream `NOTICE`: "Caveman / Copyright 2026 Julius Brussee") | `review-practice` (finding format), `docs/engineering.md` |
| [pbakaus/impeccable](https://github.com/pbakaus/impeccable) `2f98774` | Apache-2.0 | `ux-quality` (anti-pattern list, audit/critique/polish vocabulary) |
| [ComposioHQ/awesome-claude-skills](https://github.com/ComposioHQ/awesome-claude-skills) `be2a406`, `webapp-testing` | Apache-2.0 | `web-quality` (one testing line) |
| [Panniantong/Agent-Reach](https://github.com/Panniantong/Agent-Reach) `94f06c1` | MIT, (c) 2025 Agent Eyes | `platform-reach` (the English skill and Chinese references were translated, condensed, and rewritten; the installer, doctor, cookie importer, Boss CDP runbook, and Xiaoyuzhou transcription were not adopted) |

Change statement for the Apache-2.0 sources (Caveman, Impeccable, webapp-testing): guidance was condensed and
rewritten; no file, code, or asset was copied. License text:
<https://www.apache.org/licenses/LICENSE-2.0>.

Reviewed 2026-12-01 under the same rules:

| Upstream (pinned revision) | License | Local owners it shaped |
| --- | --- | --- |
| [davidondrej/skills](https://github.com/davidondrej/skills) `0199ba9` | MIT, (c) 2026 David Ondrej | `risky-changes`, `review-practice`, `plan-and-build`, `ux-quality`, `strategist`, `docs/capabilities.md`, `docs/collaboration.md`, `docs/delegation.md`, `docs/model-integration.md`, `docs/security.md`, `docs/adr/README.md` |

Reviewed 2026-12-22 for the `ux-quality` overhaul (#178), under the same rules (ideas rewritten, nothing copied):

| Upstream (pinned revision) | License | Local owners it shaped |
| --- | --- | --- |
| [anthropics/skills](https://github.com/anthropics/skills) `c82f95b`, `frontend-design` | Apache-2.0 | `ux-quality` (plan before code, reject what a similar brief would also produce) |
| [emilkowalski/skills](https://github.com/emilkowalski/skills) `82d613b` | MIT, (c) 2026 Emil Kowalski | `ux-quality` `craft.md` (motion by frequency, origin and exit speed) |
| [vercel-labs/web-interface-guidelines](https://github.com/vercel-labs/web-interface-guidelines) `434b7f9` | MIT, (c) 2025 Vercel Labs | `ux-quality` (state in the URL, form and target rules) |

`ux-quality` also distils six public design talks supplied by the owner (notes in #178); their unsourced
statistics were left out.

One file is adapted code rather than rewritten guidance:
[`brand-sweep/domains.py`](./.agents/skills/brand-sweep/domains.py) comes from
`skills/domain-checker/scripts/check_domains.py` at `0199ba918e835c0801db67ea4fc03039a5cc9974`, with an SPDX header
and https-only endpoint and redirect rules added; its test is local.

### Intake decisions: davidondrej/skills

All skills at the revision pinned in `make upstream ID=davidondrej-skills` were
triaged on 2026-12-01 (the archived `skills-backup/` tree was not).

| Upstream | Decision and reason |
| --- | --- |
| `risky-changes` | rewritten as the `risky-changes` skill: no owner required live measurement before a costly change |
| `domain-checker` | script adopted into `brand-sweep` as `domains.py`: replaces a manual domain check with a deterministic one |
| `larp-detector` | `review-practice` reference: nothing covered judging an outside contribution's origin |
| `total-review` | method only, same reference: neutral packet and rated findings; its models and full permissions declined |
| `git-worktree` | `collaboration.md`: it said to use worktrees, not how to set one up |
| `goal-loop` | `delegation.md`: unattended runs had no written contract; also linked |
| `adr-verbatim` | ADR rules: stops invented rationale in a recorded decision |
| `designs` | `ux-quality`: redesign options must be renders of the real app |
| `better-prompt` | `strategist` role: widens options beyond what was asked |
| `decisions` | `plan-and-build`: report choices the builder is unsure of |
| `openrouter`, `effective-agent-skills` | linked as too large to carry; key rules noted in `model-integration.md` and `capabilities.md` |
| `global-agent-guardrails` | linked: changes machine-wide agent settings; noted in `security.md` |
| `persistent-localhost` | link only: macOS service installer that persists beyond the project |
| `handoff` | declined: `agent-handover` and its template cover it |
| `ask-then-build`, `before-building`, `4x4` | declined: `plan-and-build` covers clarifying, and asks one question at a time, not in batches |
| `read-all-adrs`, `occams-razor` | declined: `make where` and `systematic-debugging` cover them |
| `state`, `remind`, `keep-track`, `file-tree`, `stop-overthinking`, `setup-help` | declined: personal reply formats, not project capabilities |
| `image-prompt`, `prompt-for-others` | declined: one-off prompt writing with no project oracle |
| `deepapi`, `deep-research`, `deep-scrape`, `varied-search` | declined: paid single-vendor API; `platform-reach` and `researcher` cover research |
| `fable-review`, `gpt-review`, `gemini-review`, `kimi-review`, `muse-review`, `codex-subagent`, `nagent`, `bb-cli`, `bb-plugins`, `boat`, `cmux`, `herdr`, `rename`, `self-archive`, `fireflies-transcript` | declined: tied to specific hosts, vendors, or model IDs |
| `repo-sync` | declined: automatic commit and push breaks the contract |
| `rename-process` | declined: rare machine and service move; `brand-sweep` covers renaming in code |
| `anti-sleep` | declined: personal machine upkeep |
| `github-outside-sandbox` | declined: one host's sandbox escalation |
| `fable-safe-prompt` | declined: rewords prompts to get past model safety classifiers |

Reviewed 2026-12-17 under issue #173:

| Upstream (pinned revision) | License | Local owners it shaped |
| --- | --- | --- |
| [t3dotgg/tstack](https://github.com/t3dotgg/tstack) `b4260d8` | MIT, (c) 2026 Theo Browne | `pr-lifecycle`, `agent-handover`, `review-practice`, `docs/collaboration.md`, `docs/skills.md` |

One file is adapted code rather than rewritten guidance:
[`pr-lifecycle/pr_wait.py`](./.agents/skills/pr-lifecycle/pr_wait.py) comes from
`skills/babysit-pr/scripts/pr-wait` at `b4260d887cf22bd26617cdf86847138577d46414`,
with an SPDX header, opt-in `--wait-bot` (default none so repos without Greptile
or Macroscope do not hang), workspace-local `.agent/pr-wait` state/lock storage,
`--timeout` and per-call `gh` timeouts, control-char/ANSI sanitization with
untrusted-data framing on PR comments, and injectable runners for local tests.

### OpenAI plugin examples

Reviewed selected examples on 2026-12-20. `make upstream ID=openai-plugins`
lists the exact paths at the reviewed revision. The catalog has no blanket
license. The selected Notion examples carry the MIT license (Copyright 2025
Notion Labs, Inc.), Superpowers uses MIT (Copyright 2025 Jesse Vincent) and
Figma points to its Developer Terms. No license was identified for the other
selected examples. Local instructions and examples were written independently.

| Source area | What changed here |
| --- | --- |
| Notion | Meeting prep ends with an agenda. Recaps preserve uncertainty. Plans link requirements to tests. |
| Figma and Build Web Apps | Map a supplied frame to local components and verify the actual interaction after a fix. |
| Data Analytics and Build Web Data Visualization | Reconcile rates and totals, then check charts in the delivered file. |
| Superpowers and Plugin Eval | Use realistic request wording in descriptions and check nearby requests for misrouting. |

Other specialist and provider workflows stay upstream until a project needs
them. No plugin code, manifests, hooks, service connections or permissions
were imported. Revert the intake commit to undo these changes.

### Intake decisions: t3dotgg/tstack

All 10 skills at the revision pinned in `make upstream ID=tstack-skills` were
triaged on 2026-12-17.

| Upstream | Decision and reason |
| --- | --- |
| `babysit-pr` (+ `scripts/pr-wait`) | adapted into `pr-lifecycle` + hardened `pr_wait.py`: replaces ad-hoc sleep loops with an event-driven PR watcher; drops T3-only and `.macroscope` coupling and fixes infinite wait without gating bots |
| `file-pr` | adapted into `pr-lifecycle`: problem-first title/body, Verification section, honest model attribution, pre-submit leak check, and REST fallback; reconciled with `docs/collaboration.md` draft-to-ready and `ci-local` hash |
| `leaving-pr-comments` | adapted into `pr-lifecycle`: `[!NOTE]` agent-on-behalf-of-user callout, pre-post leak check, and verify comment URL before resolving threads; respects outbound-message authorization |
| `modernize` | adapted into `pr-lifecycle` (+ `docs/collaboration.md` pointer): conceptual drift check beyond clean rebase, `MODERNIZE`/`REWORK`/`CLOSE` gate before pushing, `git range-diff`; gates force-push and close on owner permission |
| `takeover` | adapted into `pr-lifecycle`: preserves verified Git authorship and `Co-authored-by` (including squash merges), replacement-branch commit import, anti-sunk-cost verification, and source-PR recheck |
| `full-stop` | guardrails distilled into `pr-lifecycle` and `docs/collaboration.md`: disable auto-merge/merge-queue while iterating, WIP-on-pushback (`gh pr ready --undo` + `WIP:`), ready-unmerged receipt; drops `"Full stop."` trigger and blanket permission overrides |
| `catch-up` | distilled into `agent-handover`: `DROP` vs `CONTINUE` staleness triage (owner-approved close, keep shared issue open for teammate PR), 4-bullet 15-second brief, and handle-only resource cleanup; drops T3-only thread settle and implicit auto-close |
| `council` | distilled into `review-practice` (`references/outside-and-panel.md`): round barrier (no edits before all panel reviewers finish) and `git diff --shortstat` diff-bloat stop; drops `N/10` scores, unbounded loops, and hardcoded vendor models |
| `sol-loop` | declined: vendor-locked (`GPT Sol`, T3 `delegate_task`), conflicts with `blocker`/`ship-with-residuals` verdicts, duplicates `plan-and-build` + `review-practice` (2-line blocker-ID tracking and round-cap escalation noted in `review-practice`) |
| `full-send` | declined: conflicts with one-way-door contract (`AGENTS.md`, `project.toml [autonomy]`, `docs/delegation.md`): authorizes unattended merge, force-push, and overriding human-review stamps on a two-word phrase |

### Vendored skill tree: security-audit

This tree is different from the distilled material above: its phase companions,
ten domain companions, `report-schema.json`, both Node validators, their tests,
and the upstream license are vendored unchanged; the local `SKILL.md` is
condensed and `PLANNING.md` was added for setup, coverage, severity, and budget
detail. Attribution and the exact change record are in
[`.agents/skills/security-audit/ATTRIBUTION.md`](./.agents/skills/security-audit/ATTRIBUTION.md).

| Upstream (pinned revision) | License | Local owner |
| --- | --- | --- |
| [cloudflare/security-audit-skill](https://github.com/cloudflare/security-audit-skill) `c1c8a8c` | MIT, (c) 2025-2026 Cloudflare, Inc. | `security-audit` (vendored tree; `SKILL.md` condensed) |

The other reviewed collections (Ponytail, Archify, Graphify, Understand
Anything, UI UX Pro Max, vercel-labs/skills, REA, API Anything) are linked as
routes in [`resources.toml`](./resources.toml), not copied.

The MIT License text below applies to each MIT source above (Superpowers, both
Addy Osmani repositories, Agent-Reach, davidondrej/skills, t3dotgg/tstack, and
the security-audit skill), with its own copyright line from the table.

## License (replica-skill; same MIT text for the sources above)

Copyright (c) 2026 Jake Schincariol

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
