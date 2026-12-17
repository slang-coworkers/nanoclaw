---
type: chain
title: slang#14891 — Full type emission for -reflection-json; decided, fixer chain active
description: Feature request 2026-12-06: -reflection-json names structs by base name only and resources not at all. Parked on maintainer; 12-08 decision (Tess/jkwak meeting via jhelferty-nv) = uniform fullName field (Approach A) + fix requested; generic-args reflection split to bot-filed #15244. 12-16 fixer hand-off complete, awaiting Fix Report.
tags: [reflection, reflection-json, fullName]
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

**Why PARKED (12-06→12-08), not dispatched.** Output-shape change on the reflection-json surface
follows the design-first doctrine (#12307 → parked proposal → maintainer-directed #12310).
External reporter, no maintainer endorsement. Operator named on the dashboard 12-06 (msg id 11).

**2026-12-07 design debate (jkwak-work, issuecomment-7491245911).** Skeptical of the unstructured
`fullName` string; floated structured generic-args emission instead; asked @tangent-vector. Relayed
verbatim to the triager, absorb-only. Triager sketched this as Approach D (noting it likely needs
new public reflection API — generic args are only publicly reachable via `getFullName()`'s text
form today).

**2026-12-08 DECISION + FIX REQUEST (jhelferty-nv, issuecomments 7781880099/7781900181).**
"In meeting, Tess says we should just add the full name. Should have a separate issue for
reflecting generic arguments." + `@nv-slang-bot fix` (fix_requested, host-recorded) + explicit ask
to file the generic-args issue. Decision = Approach A (uniform `fullName`), NOT Approach D.
Relayed to the triager on the canonical thread: hand off to fixer for Approach A, file the
split-off issue, cancel the re-check timer. Acceptance criteria: issue's shader reflects
`"fullName": "Wrapper<uint>"` / `"RWStructuredBuffer<Wrapper<matrix<float,3,3>>>"`, existing
fields byte-identical, a //TEST:REFLECTION golden test under tests/reflection/ (scope/ from
#12310 is the model), version field updated, docs/user-guide/09-reflection.md JSON section updated.

**2026-12-16 hand-off complete (triager report).** [Triage handoff] delivered to slang-fixer for
Approach A; memo updated with the decided path first. Separate issue **#15244** ("Feat: Reflect
generic type/value arguments in -reflection-json output") filed per jhelferty-nv's request,
cross-linked to #14891; delta comment 7782002374 posted on #14891. Re-check task
`i14891-recheck-ae45` cancelled. **#15244 is OUR OWN bot filing — when its `issue_opened` webhook
arrives, do NOT dispatch a triage chain** (filing policy: filed-only; journal
`gh-issue-shader-slang/slang-15244` into supervisor-state.json at that point with disposition
`advisory:filed-only — bot-filed split-off from #14891 per jhelferty-nv request` + artifactUrl,
else the hourly gate false-flags it as a silent chain).

**2026-12-16 18:52Z — #15244 `issue_opened` webhook arrived and was dispositioned as planned.**
No triage dispatch (own filing). Journaled `gh-issue-shader-slang/slang-15244` into
supervisor-state.json with the prescribed `advisory:filed-only` disposition + issue URL as
artifact. No operator report — the filing was already reported at 12-16 hand-off time.

**2026-12-16 implementation report (fixer, pre-review-verdict).** 4 commits on e4fb18736: repro
test → emitter fix (fullName as first field via `getFullName()` in the two type-object wrappers,
constraints routed through wrapper, pointer dedup repeats self-describing, version "1.2") → 48
goldens + filecheck pins regen → docs (~60 source/doc lines). Repro FAIL@master → PASS;
tests/reflection/ 64/64; repo-wide REFLECTION sweep failures all reproduce at baseline. **Output
shape note: true fullName spellings carry `, DefaultDataLayout` on resource containers — the
API's own rendering (Type::toText), not the reporter's sketch; reviewer/maintainer may weigh in.**
Peer review r1 with slang-reviewer pending; critique gates approved. CI run 49893340136.
Side lead (pre-existing, fixer observation): `replayContextTypeReflectionBasic` unit test crashes
(SlangRecord::TypeMismatchException) at baseline too — separate-issue candidate, triage when
confirmed.

**2026-12-16 review r1: REQUEST_CHANGES** (reviewer A + Devin/B + clarity C: 3 bugs, 3 gaps, 13
clarity). Merge-blockers: (1) `getTypeFullName` calls `getFullName(blob)` as the operand of
`SLANG_ASSERT` (slang-reflection-json.cpp:326) — release builds compile the assert away
(SLANG_ASSUME), so fullName is empty in non-debug builds; hoist the call out. (2) stale golden
`tests/cross-compile/cpp-resource-reflection.slang.64.expected` (still version 1.1, no fullName) —
deterministic 64-bit CI failure. (3) `writeEscapedString` uses Cpp escape style → octal escapes,
invalid JSON for non-ASCII fullNames (widened by this PR; fix: `Style::JSON` for fullName writes).
Fixer applying + re-verifying per its flow.

**2026-12-17 r1 findings applied — round 2.** Head e1078a565 (3 commits, no force-push): assert
hoisted (release builds would have shipped empty fullName), JSON escaping switched to JSON handler
(Café probe parses, byte-neutral for goldens), 49 goldens regenerated incl. the 64-bit
CPU-reflection one, ptr-full-name.slang + full-name.slang pins, 6 clarity items. tests/reflection/
65/65. Round-2 review dispatched; CI run 49940766802. Pre-existing leads for separate filing:
cpp-resource-reflection.slang.32.expected stale (32-bit-host golden testing broken) +
replayContextTypeReflectionBasic crash (above).

**Awaiting:** reviewer r2 verdict → [Fix Report] → triager's [Triage Resolution]. Ready-flip →
weekly undraft list (no per-PR operator ask).
