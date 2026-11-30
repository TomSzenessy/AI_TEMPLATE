# Orchestration

<!-- index: operate | How Conductor hands issues to agents here: profiles, skills, labels and merge rules | Several agents work on this repository at once, or a task got the wrong instructions. -->
<!-- covers: .conductor/** -->

Conductor is an optional service outside this repository. It assigns issues to agents, reviews
their changes and merges them. Without it these files do nothing.

## What an agent receives

The profile files in `.conductor/profiles/` decide which instructions and which of the skills in
`.agents/skills/` a task gets. Conductor reads them from `main`, picks one per task and shows the
choice before the agent starts:

1. the profile the issue names (label `agent:<name>`),
2. else the best match of its labels, the files it touches and its kind,
3. else `default.md`.

Add `skill:<name>` to give a task one more skill. Fields are listed in
[`../.conductor/profiles/README.md`](../.conductor/profiles/README.md).

## Labels

| Label | Effect |
|---|---|
| `conductor` | Hand this issue to the agents |
| `agent:<name>` | Use that profile |
| `skill:<name>` | Add a skill |
| `difficulty:low`, `medium`, `high` | Which strength of agent takes it |
| `priority:cleanup`, `normal`, `high`, `critical` | Queue order |

Native issue dependencies and sub-issues set what waits for what.

## Boundaries

- Only people change `.conductor/`. Conductor never merges an agent's change to it.
- Changes under `.agents/` and `.claude/` need a person's approval before they merge.
- `make done` stays the completion gate; a profile cannot weaken `AGENTS.md`.
- To wait for a GitHub Actions workflow before merging, name it under *Flow* in the panel.
