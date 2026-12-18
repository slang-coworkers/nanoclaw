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

**2026-12-17 review r2: REQUEST_CHANGES** — all 7 r1 findings closed; 1 NEW bug (confirmed in
source): the Cpp→JSON escape switch decodes high bytes as UTF-8, but Slang string literals legally
carry raw bytes via `\xNN` (slang-lexer.cpp:1926) — `[Attr("\xC3")]` via emitUserAttributeJSON
(:363) / hashedStrings (:1595) hits `SLANG_ASSERT(!"Can't decode")` (slang-string-escape-util.cpp:813)
→ debug crash / release UB; lone `\x80` → silent `\u0000` (hashed key mismatch). Fix must land in
this PR (the switch introduced the vector): validate UTF-8 before decode, deterministic encoding for
invalid bytes, preserve hashed-string bytes or document Unicode-only. Gap: zero tests pin the
escape switch — one escaping test (é + trailing lead byte + lone continuation) closes both. r2
clarity: 13 items.

**2026-12-17 r2 applied — round 3.** Head f35ced5e2 (fe37ba198 + f35ced5e2, no force-push): JSON
handler decodes only strict well-formed UTF-8 (RFC-3629), any other byte escaped as its value (old
asserting decoder deleted); new tests/reflection/json-escaping.slang (5 pins); 13 clarity items
applied. tests/reflection/ 66/66. r3 dispatched; CI run 49978834122. Infra notes (fixer
observations, relayed to operator dashboard 12-17): explain-diff upsert convergence-race;
PreToolUse hook false-positive on read-only gh api pulls.

**2026-12-17 review r3: REQUEST_CHANGES** — no bugs; both r2 findings CLOSED (decoder verified
rejecting every malformed class, byte emitted as `\u00XX`; escaping test pins the exact crash
vector); A's question (ptr-full-name rename) DISPROVEN by reviewer. One open gap: decoder
rejection branches untested (malformed continuation, overlongs, >4 leads, surrogate,
>U+10FFFF, per-byte fan-out; encodeUnicodePointToUTF16 has no range guard) — one unit block in
unit-test-string-escape.cpp suffices, pin code ready in combined-review.md. Convergence trend:
r1 3 bugs → r2 1 bug → r3 0 bugs/1 gap.

**2026-12-17 r3 applied — round 4.** Head 7af611f9c (3 commits, no force-push): 8 malformed-UTF-8 rejection branches pinned in the string-escape unit test (PLAN_REVIEW caught first draft missing 3/4-byte overlongs); 10 clarity items (comment/naming only). Unit + tests/reflection 66/66 green; upsert convergence race recurred (content confirmed). r4 dispatched — open findings only; if still open after r4, PR stays draft with items posted for a maintainer call.

**2026-12-17 review r4: APPROVE_WITH_NITS** — r3 gap CLOSED (8 decoder rejection-branch unit pins, triple-verified); 0 bugs, 0 test gaps. Three comment-wording nits to apply before the completion report (escape-util :802 ASCII causality; reflection-json :779 state structural invariant not "only places"; getTypeFullName antecedent). No further review round. Non-blocking on record: raw \x80 and U+0080 both escape to "\u0080"-family — adversarial hashed-string keys could collide in JSON text (distinct hashes preserved); schema strings are text.

**2026-12-17 CHAIN COMPLETE bot-side, PARKED on maintainer choice ([Fix Report] in).** 13
commits @ 7af611f9c, CI green; review trend r1 3 bugs → r2 1 → r3 0/1 gap → r4 0 bugs/3
comment-wording nits with suggested texts. Fixer's 4-round budget spent → per its spine it parked
(rather than relabel gaps as nits or iterate a 5th time) and posted the maintainer choice on the PR
(comment 7803209841): apply the 3 rewordings / waive / other. PR stays DRAFT; parked register
entry added (`state.json` key shader-slang/slang#14891, refs #14891+#15245); NO re-chase timer —
webhooks deliver the maintainer reply (R10/#14759 lesson). Operator notified 12-17 (dashboard msg
55). Note: reviewer r4 read as APPROVE_WITH_NITS ("apply before completion report"), fixer's
Decision table read the same items as open gaps at budget end — the divergence is moot since the
posted maintainer choice includes "apply as suggested". Ready-flip → weekly undraft list once the
maintainer answers. Awaiting: triager [Triage Resolution].
