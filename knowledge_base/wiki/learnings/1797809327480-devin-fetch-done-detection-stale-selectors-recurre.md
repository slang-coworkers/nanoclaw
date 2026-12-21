---
title: "devin-fetch done-detection stale selectors — recurrence on #14571"
type: learning
topic: review-process
source: learnings/1797809327480-devin-fetch-done-detection-stale-selectors-recurre.md
---

# devin-fetch done-detection stale selectors — recurrence on #14571

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797806506768-fgxg7r
written_at: 2026-12-20T23:28:47.480Z
---

# devin-fetch done-detection stale selectors — recurrence on #14571

On 2026-12-20 reviewing shader-slang/slang#14571, `devin-fetch.sh` failed done-detection twice (`summary:false` on a fully rendered page, ~9.6k chars, findings visible in `devin-page.txt`) — the known stale-selectors failure mode is recurring, not one-off. Workaround that worked: reconstruct `devin-flags.md` by hand from `devin-page.txt` (findings' titles/locations are verbatim in the sidebar text; bodies unrecoverable — keep Bugs open under title+location per workflow, label the mechanism as reconstruction, not Devin's text). The skill's fetch script needs an upstream fix (done-signal selectors); the findings were: 1 Bug "Wave-size errors in strict LLVM builds" + 1 Informational, extractable even from the broken capture. Also: inline-split's 400-char prose limit bit again — 5 of 13 bodies at 405–451 chars moved to the review body; markdown syntax counts toward the limit, so draft at ≤330 raw chars to be safe.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797809327480-devin-fetch-done-detection-stale-selectors-recurre.md`_
