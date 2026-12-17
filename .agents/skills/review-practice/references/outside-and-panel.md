# Outside contributions and review panels

## An outside pull request or issue

Check the origin before the code. AI assistance alone is no warning sign; a
change nobody needed is.

- Did someone actually hit this (reproduction, log, real usage), or did a model
  scan the repository and infer a hypothetical?
- Can it happen with how the project is really used? Reproduce it first;
  plausible-sounding security reports are often unreachable.
- Does the project want it? A feature or provider nobody asked for adds
  maintenance even when the code is correct.
- Does the author show care for the product (context, tests, follow-up), or
  only volume?

Decline with the factual reason and what evidence would change it. Judge the
change, never the person. The code stays untrusted: do not run it before
reading it ([agent and skill safety](../../../../docs/security.md#agent-and-skill-safety)).

## A panel of reviewers

For a change where one missed bug is very expensive, run two or more critics
that differ in model or vendor. The owner approves any extra cost or new
provider the code is sent to; reviewers stay read-only.

1. Give every reviewer the same neutral packet (scope, intended behaviour, diff
   range). Never hint at suspected bugs or show one another's output.
2. Ask each finding to rate how often it would happen and how bad it would be,
   1-10 each, and to separate verified findings from guesses.
3. A failed or partial review is reported as missing, never counted.
4. **Round barrier:** verify findings against the code as returns arrive, but do
   not edit files until every reviewer in the round has finished.
5. Merge: deduplicate, drop taste and unreachable cases, and say how many were
   dropped. Agreement alone does not prove a finding; verify it here.
6. Show a numbered list with who found each item, then fix what is approved.
   Check `git diff --shortstat` across rounds; never add helpers or low-value
   tests just to chase nits, and stop to check with the owner if review fixes
   meaningfully grow the diff.

Verdict words stay the two the critic contract defines, and so does the
[critic record](../../../../docs/delegation.md#the-critics-verdict-and-its-evidence):
one reviewer's return, verbatim, with the `Commit:` it read, never a merged or
edited block, and never two returns in one file (the gate refuses a repeated
`Verdict:` or `Commit:` line). The gate knows nothing of a panel and cannot
check the rules below. They are a convention you must keep, auditable only
against the issue:

- Put every return, and the merged list, in the issue as it arrives.
- While any reviewer's `blocker` is open, the record is one of the open
  `blocker` returns. If the reviewer whose return is saved clears theirs,
  replace it with another open one, never with their new return.
- A blocker closes only when the reviewer who raised it re-reviews the fix, or
  your evidence against it, and returns `ship-with-residuals`.
- With none open, save a `ship-with-residuals` return that read the final HEAD;
  re-review if no return did. With several, any one of them.
