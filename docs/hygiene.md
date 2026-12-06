# Code and files that justify themselves

<!-- index: operate | Deprecation markers, orphan files, change coupling, dependency graph, and guardrails | Code or files look stale, duplicated, or violate boundaries. -->
<!-- covers: tools/kit/hygiene.py tools/kit/reachability.py tools/kit/coupling.py tools/kit/depgraph.py tools/kit/guardrails.py -->

## Code that cannot rot silently

Markers are plain comments and work in any language:

- `DEPRECATED(remove-by=YYYY-MM-DD, use=<replacement>)` next to replaced code.
  `make check` reports it after the date (advisory since #9), so a duplicate path
  either dies or gets a deliberate new deadline. `make garden` lists dates due within 30 days.
- A language deprecation annotation (`@deprecated`, `@Deprecated`) needs a
  `remove-by=` date on its line or within the next three lines.
- Task markers in code should reference an issue (`#123`, a URL, or `Local-WAL`),
  because open work lives in the issue register, not in comments.
- `FILL-IN:` placeholders left by `make new` are reported until replaced, so a
  half-written skill, role, or doc cannot rot unnoticed.
- A workflow `run:` block longer than 10 lines fails: CI logic belongs in
  `tools/` where it is unit-tested and runs locally (`repoctl ci <check>`).

## Files that justify themselves

A compact repository is the one property that every reader pays for, so it is
checked rather than hoped for.

- `orphan-files` **advises** on a tracked file that nothing reaches: no
  document's `covers:` glob claims it, `make sync` does not generate it, and no
  code imports or names it. Every message says why the file may still be
  legitimate (a test tree a runner discovers, a `migrations/` or `management/`
  tree a framework walks, a `module:callable` or `path:line` reference) and
  names the fix for the rest — import it, bind it, or delete it. Advice, not a
  block: the honest claim is only "nothing in this tree names this file", the
  former blocking class proved wrong in each new ecosystem it met (a bare
  `src/`, `module:callable`, an adopted project's own `tools/`), and a wrong
  block is permanent in a project that has no upgrade path. A name two files
  share resolves to neither, so one stray mention of `index.py` cannot mask a
  dead file.
- Kit artifacts are exempt by default, from a list built out of the kit's own
  constants (`tools/kit/reachability.py`), so a project never has to justify a
  file the kit itself wrote.
- `host-read-config` **advises** on files only a host convention reads (editor,
  git, hosting, scanner config), for the same reason.

- `file-hygiene` blocks tracked secrets (`.env*`, key files, literal credentials);
  `file-hygiene-allowed` **advises** with every path a project exempted through
  `[checks.file-hygiene] allow_paths`, and its reason
  ([`capabilities.md`](./capabilities.md#exempting-one-path-from-file-hygiene)).

## Structure and deterministic guardrails

- `architecture-boundaries` **blocks** (`make check`) on circular imports inside
  `project.toml [architecture].acyclic` and on forbidden cross-layer imports in
  `[[architecture.rules]]` (Python, JS/TS, Go, Rust). Every rule carries a
  `reason` message telling the author how to fix the root cause instead of
  patching around it. Run `make graph [TARGET=<path>] [FORMAT=mermaid]` for
  instant blast-radius and dependency maps.
- `project-guardrails` **blocks** (`make check`) on patterns declared in
  `[[guardrails.ban]]` (outside optional `allow` globs), and when
  `[guardrails] strict_bar = true` also blocks on `bar-lowering`. Run
  `make guardrail ID=... PATTERN=... MSG=...` (or `FROM=... FORBID=... MSG=...`)
  to append a new ban or layer boundary and immediately scan existing code so
  old weeds get cleaned up too.
- `bar-lowering` **advises** (in `make garden` and `make review-packet`, or
  blocks under `strict_bar = true`) when newly added diff lines introduce
  unexplained suppressions (`@ts-ignore`, `eslint-disable`, `# noqa`,
  `# type: ignore`), skipped tests, or bare error swallowing (`except: pass`,
  `catch {}`). Never use code comments as excuses to rationalize workarounds.
- `change-coupling` **advises**, from recent git history, when two areas keep
  changing together. That is what a wrong seam looks like over time, and it is a
  judgement, so it never blocks.
- `revert-rate`, `adr-ratio`, and `unused-capabilities` **advise** in
  `make garden`: elevated git reverts signal missing deterministic checks;
  high product `LOC / ADR` (>5,000) signals missing non-obvious ADRs in
  [`adr/`](./adr/README.md); unreferenced local skills or rules are flagged for
  pruning before `.agents/` bloats.

## Product guardrails

Steps a fresh agent skipped in a real build trial are checks, each naming its fix:

- A tracked backlog (`docs/*WAL*.md`, `TODO.md`, `BACKLOG.md`, `TASKS.md`,
  `ROADMAP.md`) fails: live work goes to issues, or to ignored `.agent/wal/`
  (`make issue` writes it there when the repository has no GitHub remote).
- Every active product surface needs an owning doc: some `<!-- covers: -->`
  binding must match files under its path.
- In a UI project (`[kit].ui_kinds`, by `project.toml` kind) an accepted vision
  requires `docs/design.md`. (A rule that `quality_oracle` must mention
  `ux-quality` was retired: a keyword in prose is not a review; the real
  `make ui-review` gate in [`building.md`](./building.md) replaced it.)
- Owners in `project.toml` must be handles or team names, not emails.
