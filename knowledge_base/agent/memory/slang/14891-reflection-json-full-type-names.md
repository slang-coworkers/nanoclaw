---
type: chain
title: slang#14891 — Full type emission for -reflection-json; parked on maintainer sign-off
description: Feature request 2026-12-06 (external, OppositeNor): -reflection-json names structs by base name only and resources not at all; triager recommends uniform fullName field via getFullName() + version 1.1→1.2. Parked for maintainer sign-off (output-shape change, #12310 design-first precedent); one-shot re-check 2026-12-20.
tags: [reflection, reflection-json, fullName, parked]
---

# slang#14891: Full type emission for `-reflection-json`

**Chain shape.** issue_opened webhook 2026-12-06 → dispatched to slang-triager (thread
`gh-issue-shader-slang/slang-14891`). Triage complete same day: feature-request, low severity,
P3, reflection JSON emission, no duplicate. Repro'd on local master (scratch/i14891/);
decision brief posted on the issue (comment 7465303915). Detailed memo:
[triage-memos/triage-14891.md](triage-memos/triage-14891.md).

**The ask.** `-reflection-json` / `ProgramLayout::toJson()` emits struct types with base name only
(`"Wrapper"` for both `Wrapper<float3x3>` and `Wrapper<uint>`) and resource types with no name;
`TypeReflection::getFullName()` already has the full name. Recommended Approach A: uniform
`fullName` field on every type object, emitted once in `emitReflectionTypeJSON` /
`emitReflectionTypeLayoutJSON` wrappers (slang-reflection-json.cpp:1156/:1169), keep struct base
`name`, bump version "1.1"→"1.2" per the #12310 precedent. Open design points for the maintainer:
(1) uniform field vs struct+resource only, (2) version bump, (3) deduped repeat types (#13190
path) must also carry `fullName`.

**Why PARKED, not dispatched.** Output-shape change on the reflection-json surface follows the
design-first doctrine (#12307 → parked proposal → maintainer-directed #12310). External reporter,
no maintainer endorsement. Operator named on the dashboard 12-06 (msg id 11).

**Disposition.** One-shot re-check `i14891-recheck-ae45` scheduled by the triager for 2026-12-20
(first re-check; keep it bounded — R10 and the #14759 lesson say webhooks already deliver
maintainer comments, so decline further re-checks if it reports no change). Hand to slang-fixer on
maintainer sign-off.

**2026-12-07 maintainer comment (jkwak-work, issuecomment-7491245911) — design debate opened, NOT
sign-off.** Skeptical of the uniform `fullName` string ("users will have to handle the
unstructured string data"); reads the real gap as the JSON not showing the generic type/value
*parameters*. Asked @tangent-vector for an opinion. Relayed verbatim to the triager 12-08 with
absorb-only (no post authorization, no fixer). The 12-20 re-check now also watches for
tangent-vector's reply / a maintainer decision, possibly a different output shape (structured
generic args) than the memo's Approach A. Acceptance criteria in the memo: issue's shader reflects
`"fullName": "Wrapper<uint>"` / `"RWStructuredBuffer<Wrapper<matrix<float,3,3>>>"`, existing
fields byte-identical, a //TEST:REFLECTION golden test under tests/reflection/ (scope/ from #12310
is the model), version field updated, docs/user-guide/09-reflection.md JSON section updated.

**Resume on:** maintainer comment on the issue (webhook → slang-triager), sign-off → dispatch
slang-fixer, or operator direction.
