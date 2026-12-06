# Feature Map & State-Chart Verification Reference

Keep one concise `docs/product/feature-map.md` in UI or workflow-heavy apps so
humans and agents share exact names for every screen, control, and user flow.

## 1. Feature map (shared vocabulary)

| Feature | Route / Entry | Key controls & states | Reusable verify command |
|---|---|---|---|
| `<name>` | `/path` | `<button/panel names>; empty/loading/error/filled` | `scripts/verify-<name>.sh` |

- Name elements as a user sees them ("left sidebar project switcher"), not
  internal component names, so bug reports and visual reviews stay unambiguous.
- Reuse a committed CLI/Playwright driver per flow instead of letting agents
  re-invent one-off scripts every session (cuts tokens and makes checks repeatable).

## 2. State-chart verification (for multi-step or concurrent flows)

For auth, billing, checkout, sync, or multi-device notifications, capture the
user-visible state machine in a short Mermaid `stateDiagram-v2` block alongside
its invariants, then verify every transition and illegal-transition guard:

```mermaid
stateDiagram-v2
  [*] --> Idle
  Idle --> Submitting : submit (valid)
  Submitting --> Succeeded : 200 OK (idempotent key)
  Submitting --> Failed : error / timeout
  Failed --> Idle : retry / edit
```

- **Invariants to prove:** no double-submit while `Submitting`, deterministic
  recovery from `Failed`, no stale state after cancel/navigation.
- Pair the diagram with before/after renders or Playwright traces in review;
  reach for property-based/UI fuzzing (fast-check, Hypothesis, Bombadil) or
  TLA+/Lean when concurrency or data-loss stakes justify formal checking.
