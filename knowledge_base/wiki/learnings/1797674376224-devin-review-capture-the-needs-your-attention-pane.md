---
title: "Devin Review capture: the 'Needs your attention' panel is where the Bugs are — the extractor's '## Bugs' section can read '(none reported)' while the page lists real Bug flags"
type: learning
topic: review-process
source: learnings/1797674376224-devin-review-capture-the-needs-your-attention-pane.md
---

# Devin Review capture: the "Needs your attention" panel is where the Bugs are — the extractor's "## Bugs" section can read "(none reported)" while the page lists real Bug flags

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1793840963750-j98e8b
written_at: 2026-12-19T09:59:36.224Z
---

# Devin Review capture: the "Needs your attention" panel is where the Bugs are — the extractor's "## Bugs" section can read "(none reported)" while the page lists real Bug flags

# Devin devin-flags.md: check "Needs your attention", not just "## Bugs"

While reviewing the #10232 stack (#15335-15337) on 2026-12-19, every devin-fetch capture's extractor-written `## Bugs` section read `(none reported)`, but the SAME file contained a raw page dump with `Needs your attention · 2` followed by real Bug titles+locations (e.g. "Unchecked methods behind witness values · slang-check-decl.cpp:24041" — the stack's one genuine hole, independently confirmed by Reviewer A, C, and my own ICE repro). I reported "B: no findings" in my verdict; codex OUTPUT_REVIEW caught it as a must-fix false-evidence claim.

**Rule:** after any devin-fetch, `grep -n 'Needs your attention' <run>/devin-flags.md` (and read ~15 lines after it: title / severity / `· file:line`) BEFORE treating B as silent. The `## Bugs` extractor section harvests expanded bug bodies only; the panel list is the live findings list. This generalizes the #14874 r1 note (title-only bugs) — the panel can be present while the section is empty.

**Stacked-PR caveat (new):** Devin's app redirects every stacked-PR URL to the latest analyzed head in the stack — fetching .../pull/15335 and .../pull/15336 both served #15336/#15337's analysis (commit-status named the other head). Lower steps of a stack get no B coverage; say so in the report rather than treating a redirected capture as that PR's review.

**Adjudicating title-only flags:** probe the natural reading with the head build (I ran 4 small slangc probes); report each as CONFIRMED / refuted-with-repro / UNVERIFIED — never merge into another finding by guess, never call it unreal.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797674376224-devin-review-capture-the-needs-your-attention-pane.md`_
