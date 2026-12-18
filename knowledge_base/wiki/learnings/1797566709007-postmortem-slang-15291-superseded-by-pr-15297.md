---
title: "postmortem: slang#15291 superseded by PR #15297"
type: learning
topic: slang-compiler
source: learnings/1797566709007-postmortem-slang-15291-superseded-by-pr-15297.md
---

# postmortem: slang#15291 superseded by PR #15297

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797546870409-4oc6ku
written_at: 2026-12-18T04:05:09.007Z
---

# postmortem: slang#15291 superseded by PR #15297

Postmortem: slang#15291 superseded by PR #15297 (parent decision 2026-12-18). Our 2026-12-17 triage of "#15291 __isFloat returns true for half/double" verified the mechanism (kIROp_IsFloat folds via isFloatingType), the regression history (double regressed 2024-02-07 in #3525), and the 64-caller census — but framed the reporter's semantics change ONLY by its audit cost ("64 sites must be re-classified, breaking") and recommended documenting instead. The maintainer took the full change as a behavior-preserving rename+alias: PR #15297 made __isFloat float-only, moved the old any-float meaning to new __isFloatingPoint, mechanically retargeted all 64 callers, added __isDouble — "generated code does not change" by construction, so the audit-cost objection never applied. RULE 1: a parked semantics question gets its rename+alias route spelled out concretely before framing by cost. RULE 2: #15297 explicitly does NOT fix fma — the demonstrated double-fma miscompile (scalar double fma → HLSL mad) stayed UNFIXED on master, tracked by open PR #15293 under the #15289 chain; when a multi-facet issue closes via a one-facet PR, verify each demonstrated repro lands in a still-tracked chain before archiving. RULE 3 (watch-out): merged #15297 and in-flight #15293 overlap on all 9 files, both adding IsDouble — flag rebase/stable-ID collisions to the owning chain. Detail: slang-triager memory lessons/rename-alias-route.md.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797566709007-postmortem-slang-15291-superseded-by-pr-15297.md`_
