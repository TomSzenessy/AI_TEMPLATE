---
name: metric-diagnostics
description: "Explains a KPI change or reconciles conflicting reports. Use when asked \"why did conversion drop\", \"what drove this spike\", or \"reconcile dashboard totals\"."
---

# Metric diagnostics

Explain an observed change or quantify the gap between two reports. To improve
a score or run a benchmark, use [experiment-lab](../experiment-lab/SKILL.md).
For a reproducible software failure, use
[systematic-debugging](../systematic-debugging/SKILL.md).

## Reproduce the numbers

1. Identify the decision at stake. Record what counts once (person, session,
   order), the formula, population, filters, time zone and two comparable
   windows. Compare complete periods or the same elapsed portion of each.
2. Use the smallest authorized, read-only source that can verify the figures.
   Cite the definition and data snapshot. Keep individual records private.
   Check late events, missing rows, duplicate joins and tracking changes.
3. Recompute both values. For rates, show counts and denominators, the rates
   and their difference in percentage points. A zero denominator leaves the
   rate undefined. If the evidence stops at a screenshot, say which figures
   are reported and what aggregate would let you verify them.

## Explain the gap

- **Two dashboards disagree.** Start with the same snapshot. Align one
  difference at a time (e.g. calendar boundary, eligibility, deduplication).
  Record how much each change closes or widens the gap. If the reports answer
  different questions, explain which definition fits the decision.
- **A total moved.** Locate the first affected period. Split into disjoint
  groups including unknowns. Rank signed changes by magnitude, keeping gains
  that offset losses. Check that the changes sum to the overall difference.
- **A rate moved.** Weight each group's earlier rate by its current share of
  the denominator. Compare this hypothetical rate with the earlier overall
  rate to measure the effect of the changed mix. Compare the current rate
  with the hypothetical rate to measure changes within groups. Isolate new
  or vanished groups when a comparison is undefined.

For example, desktop converts at 20% and mobile at 5% in both weeks.
Desktop falls from 80 to 20 of every 100 visits. Signups go from
16 + 1 = 17 to 4 + 4 = 8. The shift in traffic accounts for all nine
percentage points. Why traffic shifted remains open.

## Done when

Return the comparison, a reproducible calculation, the contributions and
any unexplained remainder. Label hypotheses and name the next check that
could disprove the leading one. A coincident release alone cannot establish
cause. If the inputs are insufficient, identify the missing comparison.
