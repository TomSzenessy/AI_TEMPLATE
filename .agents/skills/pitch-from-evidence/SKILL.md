---
name: pitch-from-evidence
description: "Builds sourced presentations, reports and demo scripts. Use for \"turn research into slides\", \"export a PDF report\", a stakeholder update, investor or grant pitch, release notes, paper or results write-up."
---

# Pitch from evidence

Outcome: a pitch, demo script, or results write-up in which every number and
claim can be traced to a file, a run, or a commit, and every weakness has an
honest answer ready. Load this before preparing a talk, a demo, a stakeholder
or client update, an investor or grant pitch, release notes, or a results
report. The evidence rules live in
[`docs/verification.md`](../../../docs/verification.md); this skill is the order
of work.

## Steps

1. **Audience and format.** Write down who reads or listens, what they decide
   or care about, and the time or length available. The order follows from
   what they need first, not from the order the work was done in.
2. **Claim table first, slides second.** List every claim with its source:
   a file and line, a recorded run, or a commit. A number with no source is
   cut or marked as an estimate. Opinions are labelled as opinions.
3. **Attribute gains.** When showing improvement, name which step moved the
   number and by how much, measured the same way (one attempt against one
   attempt; [`experiments.md`](../../../docs/experiments.md#1-the-objective-exactly)).
4. **Caveats and questions.** Write the weaknesses a skeptic would raise and an
   honest answer to each, plus the likely questions with short answers.
5. **Do-not-claim list.** Write what the work does not show (untested cases,
   proxies, results of others, anything not built) so nobody says it under
   pressure. When numbers keep changing, keep them and their sources in one file
   under `docs/`, changed in the same PR as the work (a new document needs an
   `<!-- index: ... -->` line, a link from `docs/README.md` and `make sync`).
6. **Inspect the export.** Open the delivered deck or PDF at viewing size.
   Check that labels, units, sources and caveats survive cropping and page
   breaks. Give interactive charts a static view that shows the takeaway
   without hovering. Include a text equivalent for each essential figure.
   If export or inspection is unavailable, state exactly what was checked.
7. **Pre-demo preflight & final recount.** Run a single GO/NO-GO preflight
   check (env vars, API keys, live smoke path) and re-read every live number
   from its source right before presenting; numbers drift while work continues.

An explorable architecture or flow diagram for the deck: Archify
(`make upstream ID=archify-diagrams`, an agent skill that writes
interactive HTML/SVG diagrams), pulled only when a static image is not
enough; vet any of its scripts with `skill-scout` before running them.

## Done when

- Every number in the deliverable appears in the claim table with a source
  that a teammate re-checked, and the caveat, question, and do-not-claim lists
  exist next to it.
