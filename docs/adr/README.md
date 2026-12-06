# Architecture decision records

<!-- index: extend | Architecture decision record rules | A hard-to-reverse, surprising trade-off is made. -->

Create an ADR only when a decision is hard to reverse, surprising without
context, and based on a real trade-off. **Never write an ADR for anything
obvious from the code.** Use sequential names such as
`0001-choose-event-store.md`.

```md
# Short decision title

1-2 sentences on what was decided and why it is not obvious, plus status, date,
linked issue, and consequences a future maintainer needs.
```

Embedded judgment outlives implementation: future agents can reconstruct code
from decisions, not the reverse. For subsystem-level architecture too large for
one ADR (onboarding, auth, sync), keep a short doc under `docs/scopes/` bound
with `<!-- covers: -->`. `make garden` reports `adr-ratio` (`LOC / ADR` across
active product surfaces; target roughly 500-1,000 for non-obvious decisions,
advisory warning above 5,000).

An ADR records what was decided, not the conversation. Check each statement
against the owner's words: invent no requirement, rationale or alternative, and
label a suggestion they did not approve as open or leave it out.

Never delete or rewrite an accepted ADR: a changed decision gets a new ADR that
names and supersedes the old one, and the old one's first line gains
`Superseded by NNNN`.

Add an ADR to this directory and to [`../README.md`](../README.md) when it becomes
part of the durable architecture. Do not put routine tasks, status, or open
questions in an ADR; those belong in GitHub Issues.
