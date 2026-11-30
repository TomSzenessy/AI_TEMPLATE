# Agent profiles

One file per profile. Conductor reads them from `main` and picks one per task:

1. the profile a task names (`profile:` in its conductor block, or an `agent:<name>` label),
2. else the best match of the task's labels, files and kind,
3. else `default.md`.

| Field | Meaning |
|---|---|
| `description` | One line. The planner reads it. |
| `tags` | Issue labels that select this profile |
| `paths` | Files that select it |
| `kinds` | feature, bugfix, refactor, test_only, docs |
| `skills` | Skills to give the agent, looked up in `.conductor/skills/`, `.agents/skills/`, then `.claude/skills/` |
| `read` | Other files the agent must read first |
| `needs` | Capabilities an agent must have (`--capabilities` on its runner) |
| `vendors` | Preferred vendors, best first |
| `strength` | Minimum agent strength, 1 to 3 |

The text below the front matter becomes part of the agent's instructions. A task can ask for an
extra skill with a `skill:<name>` label. Only people may change this folder: Conductor never
merges an agent's change to `.conductor/`.
