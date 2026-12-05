# Orchestration

<!-- index: operate | How OctoPush hands issues to agents here: profiles, skills, labels and merge rules | Several agents work on this repository at once, or a task got the wrong instructions. -->
<!-- covers: .octopush/** -->

OctoPush is an optional service outside this repository. It assigns issues to agents, reviews
their changes and merges them. Without it these files do nothing.

## What an agent receives

The profile files in `.octopush/profiles/` decide which instructions and which of the skills in
`.agents/skills/` a task gets. OctoPush reads them from `main`, picks one per task and shows the
choice before the agent starts:

1. the profile the issue names (label `agent:<name>`),
2. else the best match of its labels, the files it touches and its kind,
3. else `default.md`.

Add `skill:<name>` to give a task one more skill. Fields are listed in
[`../.octopush/profiles/README.md`](../.octopush/profiles/README.md).

## Labels

| Label | Effect |
|---|---|
| `octopush` | Hand this issue to the agents |
| `agent:<name>` | Use that profile |
| `skill:<name>` | Add a skill |
| `difficulty:low`, `medium`, `high` | Which strength of agent takes it |
| `priority:cleanup`, `normal`, `high`, `critical` | Queue order |

Native issue dependencies and sub-issues set what waits for what.

## Boundaries

- Only people change `.octopush/` and `.github/` at the repository root. OctoPush stops an
  agent's change to either and never merges it.
- A person approves each change in the table below before it merges.
- `make done` stays the completion gate; a profile cannot weaken `AGENTS.md`.
- To wait for a GitHub Actions workflow before merging, name it under *Tasks* in the panel.

## What needs a person's approval

File and folder names count at any depth.

| The change | What counts |
|---|---|
| Touches agent instructions or settings | `.agents/`, `.claude/`, `.codex/`, `.opencode/`, `opencode.json`, `opencode.jsonc`, `.mcp.json`, `AGENTS.md`, `CLAUDE.md` |
| Touches build or deployment files | `Makefile`, `Dockerfile`, `package.json`, `package-lock.json`, `pnpm-lock.yaml`, `yarn.lock`, `bun.lock`, `wrangler.toml`, `wrangler.json`, `wrangler.jsonc`, anything in `infra/` |
| Touches sign-in, secrets or data | a file or folder named `auth`, `secret` or `secrets`; names starting with `.env`; anything in `migration/` or `migrations/`; `*.sql` |
| Is declared risky | the issue's `octopush` block says `risk: high` |
| Comes from an agent connected over MCP | every change, whatever it touches |

OctoPush's own rules decide; its current version may guard more than this list.
