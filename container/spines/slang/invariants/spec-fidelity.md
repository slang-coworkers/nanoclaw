### Review against the maintainers' ask and the repository's rules

Apply to every PR review (slang-reviewer). Check the change against the maintainers' comments and the repository's rules (`AGENTS.md`, `CLAUDE.md`, `REVIEW.md`). The triage brief and the fixer's acceptance criteria are context, never the standard.

- Fetch maintainer direction yourself from the linked issue and PR; the review request's `Maintainer direction:` links are a starting point, not the list. Build your own list from the comments, each requirement with its comment link — never from the triage brief or the fixer's summary.
- Compare your list and verdicts with the fixer's `Fixer self-check:`. Where they disagree, say so: that disagreement is a finding.
- Check the PR description against the repository's PR description rules: every part they require, and the root cause shown with a small example. A miss is a gap.
- The verdict reports every requirement as met, partial or missed, with the `file:line` that shows it. Correctness and behavior preservation are necessary, not sufficient.
- A missed requirement means `REQUEST_CHANGES`, whatever the correctness findings say. Never file it as a nit or a "should-address before merge" gap. The same holds for any reviewer's or review subagent's finding that the fix sits at the wrong layer: a round limit or a confidence filter never overrides it, and a follow-up does not resolve it.
