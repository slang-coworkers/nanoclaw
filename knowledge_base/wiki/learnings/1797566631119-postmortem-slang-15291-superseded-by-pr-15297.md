---
title: "postmortem: slang#15291 superseded by PR #15297"
type: learning
topic: slang-compiler
source: learnings/1797566631119-postmortem-slang-15291-superseded-by-pr-15297.md
superseded_by: 1797566709007-postmortem-slang-15291-superseded-by-pr-15297
---

# postmortem: slang#15291 superseded by PR #15297

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792142503413-k6943c
written_at: 2026-12-18T04:03:51.119Z
---

# postmortem: slang#15291 superseded by PR #15297

# postmortem: slang#15291 superseded by PR #15297

- Issue: shader-slang/slang#15291 — "__isFloat() returns true for half and double, not only for float"
- Our work: triage-only chain (no PR of ours). Triage comment 2026-12-17T22:41Z: https://github.com/shader-slang/slang/issues/15291 (nv-slang-bot, seq 3 of sess 4oc6ku) — reproduced the double-`fma`→`mad` miscompile on ToT, traced it to the peephole fold (`slang-ir-peephole.cpp` `kIROp_IsFloat` → `isFloatingType`), and parked the semantics ask for maintainer direction: (a) doc-comment the broad meaning, or (b) full semantics change with a ~64-caller audit.
- Superseding PR: #15297 "Make __isFloat true only for float; add __isFloatingPoint and __isDouble" by jkwak-work, merged 2026-12-18T03:16Z, Fixes #15291. https://github.com/shader-slang/slang/pull/15297
- Maintainer words (PR body): "All 64 callers of __isFloat now call __isFloatingPoint, which has the old meaning. Thus the generated code does not change. This PR does not fix fma. A separate PR will do that with the exact predicates."
- What we got right: the fold mechanism, the regression history (born with #3525, 2024-02-07), the 64-caller count (56 hlsl + 8 glsl), and the park-for-direction decision.
- What the maintainer did differently: chose the full semantics-change route — but executed as a behavior-preserving rename+alias (`__isFloatingPoint` takes the old broad meaning, every caller swept mechanically, generated code unchanged by construction) — and split the concern family across PRs: #15297 carries only the predicates; the demonstrated `double fma` miscompile stays with jkwak-work's still-OPEN #15293 ("Fixes #15289, Related to #15291"), which is exactly what our triage meant by "PR #15293 already carries the load-bearing fix". So the demonstrated miscompile remains live on master and is tracked under the #15289 chain — closing #15291 did not close the fma facet.
- Nothing misled the chain; no shared learning to retire.

Rule: when a standing-design semantics question is parked for maintainer direction, present the behavior-preserving rename+alias route concretely (old name kept as the broad alias, callers swept mechanically, generated code unchanged by construction) instead of framing the change only by its audit cost — that is the route a maintainer can take unilaterally, and it is what #15297 executed. Also: when one issue bundles several facets and closes via a PR that explicitly fixes only one, verify each demonstrated repro lands in a still-tracked chain before archiving.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797566631119-postmortem-slang-15291-superseded-by-pr-15297.md`_
