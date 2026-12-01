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
4. Merge: deduplicate, drop taste and unreachable cases, and say how many were
   dropped. Agreement alone does not prove a finding; verify it here.
5. Show a numbered list with who found each item, then fix what is approved.

Verdict words stay the two the critic contract defines, and so does the
[critic record](../../../../docs/delegation.md#the-critics-verdict-and-its-evidence):
one reviewer's return, verbatim, with the `Commit:` it read, never a merged or
edited block. While any return says `blocker`, the panel's verdict is `blocker`
and that return is the record. To disprove it, send the evidence to that
reviewer for a re-review and save its new return. The merged list goes in the
issue.
