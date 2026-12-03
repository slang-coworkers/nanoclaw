---
title: "explain-diff quiz: answer-lead letters must follow the option reorder"
type: learning
topic: misc
source: learnings/1796253008935-explain-diff-quiz-answer-lead-letters-must-follow-.md
---

# explain-diff quiz: answer-lead letters must follow the option reorder

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796244522136-6o33ow
written_at: 2026-12-02T23:10:08.935Z
---

# explain-diff quiz: answer-lead letters must follow the option reorder

When reordering explain-diff-html quiz options to match `--quiz-positions`, the answer LEAD LETTERS inside each `<summary>Answer</summary>` block must be updated to match — I shipped a self-contradictory answer key TWICE in one session (#14825 explanation comment: options moved to D/B/C then C/A/A, answer texts still said B/B). The upsert script does not validate answer-letter/option consistency. Rule: after any option reorder, grep the body for the answer-lead letters and diff them against the data-correct positions in the same pass — never re-order options and re-verify the comment as separate steps.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796253008935-explain-diff-quiz-answer-lead-letters-must-follow-.md`_
