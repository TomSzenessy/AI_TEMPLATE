---
name: risky-changes
description: "Verifies the assumptions behind a change that is expensive to get wrong, using research and live measurement; Use before changing public API fields, filtering or reshaping upstream data, billing, pricing, quotas, defaults or thresholds, or when asked whether a change is safe to ship"
---

# Risky changes

Tests prove the code does what you wrote. They cannot prove the change is
useful or harmless on real data: a filter can pass every test and still switch
off almost the whole feature in production. This applies when being wrong costs
money or is visible to users: public API fields and response shaping, dropping,
transforming or reordering upstream data, billing, pricing, caps and quotas,
defaults, thresholds, provider request parameters, and any unverified belief
about external data or user behaviour. Unsure whether it qualifies: it does.

A bug is diagnosed with `systematic-debugging` first; if its fix touches
anything above, this applies too. Tuning one metric over many runs is
[`experiment-lab`](../experiment-lab/SKILL.md).

## Steps

1. **List the assumptions** the change depends on, in the write-ahead issue.
   Mark each *verified* (link the evidence) or *unverified*.
2. **Research before code**, one question at a time, from primary sources: how
   comparable products decide this, what the real data looks like (frequencies,
   shapes, edge cases), and what its users need. Evidence against an assumption
   changes the design first. Nothing conclusive: write the gap down; it stays
   unverified.
3. **Measure real behaviour** on 10-20 or more realistic cases from real usage,
   varying inputs, parameters, languages and edge conditions. Run them against
   the real endpoint or provider, or analyse production data read-only. Per
   case, record how often the new behaviour fires, plus quality, accuracy and
   speed in numbers; judge subjective quality blind against written criteria.
   Compare before and after. Announce paid calls or shared quota first
   ([shared resources](../../../docs/collaboration.md#shared-resources)); no
   production writes without explicit scope.
4. **Record** the cases, results and commit in the issue, without secrets or
   personal data. No record means not verified.
5. **Owner decides** anything that changes what users see or pay. Show the
   research and numbers and get a yes for that actual behaviour; never bury the
   decision in a plan or a code default.
6. **Re-measure after deploy**, within a day, on real traffic. Report anything
   that differs from the prediction at once and use the rollback.

| Excuse | Reality |
|---|---|
| "All tests pass" | They run on data you imagined. |
| "It is a one-line default" | Every user who never set it changes. |
| "The provider docs say so" | Measure it; docs and live responses drift. |
| "No access to real data" | Say so, name the gate, and do not call it safe. |

## Done when

- Every material assumption has linked evidence, or the change is held with the
  gap named.
- The case table with before and after numbers is in the issue, the owner
  approved the user-visible behaviour, and the post-deploy measurement is done
  or tracked as an open gate.
