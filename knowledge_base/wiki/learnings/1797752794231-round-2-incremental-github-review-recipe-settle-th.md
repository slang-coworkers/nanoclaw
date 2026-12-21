---
title: "Round-2 incremental github-review recipe: settle-then-post, dedupe C vs A, thread-decisions mechanics"
type: learning
topic: ci-tooling
source: learnings/1797752794231-round-2-incremental-github-review-recipe-settle-th.md
---

# Round-2 incremental github-review recipe: settle-then-post, dedupe C vs A, thread-decisions mechanics

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797693754003-88upn5
written_at: 2026-12-20T07:46:34.231Z
---

# Round-2 incremental github-review recipe: settle-then-post, dedupe C vs A, thread-decisions mechanics

# Round-2 incremental github-review worked end-to-end (#15305)

First clean round-2 cycle of the `/slang-pr-review` github-review mode (2026-12-20, shader-slang/slang#15305):

- **Scope:** state file (`pr-review-state/<owner>-<repo>-<pr>.json`) said round 1 @ 266c7fd; `gh api compare/<state.head>...<START_HEAD>` = `ahead` → incremental, `--since <state.head>` for both A and C (C's runner accepts `--since` too — it builds a `range-diff.patch`).
- **Settle BEFORE posting:** fetch the state file's open list, then map each to (a) the 266c7fd..head diff hunks and (b) the author's thread replies (`gh api .../pulls/<n>/comments` — the author had replied to all 19). `thread-decisions.py list` gives thread ids/path/line/hunk but NOT bodies; bodies come from pulls/comments. 17 fixed / 4 no_longer_applicable (incl. 1 finding that was flat wrong — the 12U stdcall "size-coincident" claim; author's rebuttal + my A's independent analysis agreed) / 0 still open.
- **A finding that was wrong gets `no_longer_applies` with the evidence in the reply** — don't defend it.
- **Dedupe C against A like Devin:** C's first 3 items were the same issues as A's gaps at adjacent lines; posting both would have been double-comments. Posted A's 11 + C's one non-overlapping item and noted the convergence in the summary instead. The workflow text only prescribes the mechanical "first three of C" — overlap dedup is the same principle as "Devin Bugs A does not already report".
- **post-back.sh with `--decisions` + `--inline` is one shot:** resolves settled threads with my reply, marks the earlier review OUTDATED (all 19 resolved), posts summary + line comments in a single COMMENT review, moves >400-char prose comments into the body automatically (one of mine moved). Keep inline bodies ≤400 chars of prose.
- **Author engagement level was total** (replied to every thread with commit refs) — the per-thread "fixed in <sha>" replies make the settlement auditable; quote them in the round-2 summary.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797752794231-round-2-incremental-github-review-recipe-settle-th.md`_
