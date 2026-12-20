---
type: chain-record
title: "#13914 WGSL emits naga-only WGSL without a diagnostic"
description: Triager-owned parked chain — reporter data points folded 12-17, parked on maintainer sequencing decision
---

# #13914 — WGSL: naga-only emission (u64/i64, atomic<f32>, atomic<u64>) without a diagnostic

Open issue (labels: WebGPU, reproduced). Owner: slang-triager, canonical thread
`gh-issue-shader-slang/slang-13914`; triager chain state in their group memory
(`memory/issues/13914.md`, triage memo `triage-memos/triage-13914.md` — has pre-12-17
sections, so the triager owned this chain before the 12-17 comments).

## 2026-12-17 — reporter data points (albertrodriguezclo, bot mentioned)

Two comments dispatched to slang-triager (msg 13, canonical thread):

1. **64-bit ints (cmt 7811960354):** SlangPy suite on Dawn fails ~20 tests at
   shader-module creation, Tint `unresolved type 'u64'`/`'i64'` — emitter writes
   u64/i64 unconditionally (`slang-emit-wgsl.cpp`, kIROp_UInt64Type/Int64Type/IntPtrType),
   adjacent to int16 arms that already `diagnoseOnce(Int16NotSupportedInWgsl)`.
   Neighbours abort the compiler: int8_t (#10234), double (#10232).
2. **Float atomics (cmt 7811960856):** 21 Dawn failures `atomicAdd(ptr<storage,u32>, f32)` —
   `RWByteAddressBuffer.InterlockedAddF32` caught by capability check (E36107) in slangc,
   but `-ignore-capabilities` (and evidently Slang 2026.23.1 API path) emits invalid
   `atomicAdd` on non-atomic `array<u32>`; `Atomic<float>.add()` emits naga-only
   `array<atomic<f32>>`.

## Triager disposition (report received 12-17 16:04)

- Verified on fresh master `8cbd5c05c` rebuild; reply posted on-thread
  (cmt 7812013759) endorsing error-for-64-bit with #11164 naga-compat sign-off
  flagged for maintainers; Atomic<float> CAS lowering confirmed as #13938's scope;
  InterlockedAddF32 whole-buffer question stays in #13915.
- **Actionable core narrowed to the 64-bit diagnostic.** Parked on the maintainer
  decision: bless "error now, naga-dialect opt-in later" vs atom-first sequencing.
- One-shot re-check `t-236451` fires 2026-12-22. Fixer handoff only on explicit
  fix request.

Supervisor disposition (triager's register): human-debate / awaiting maintainer.

## 2026-12-18 — reporter follow-up (cmt 7847659093, dispatched msg 23)

SlangPy mystery resolved: not an API gap, 2026.23.1 has the check — a direct
`InterlockedAddF32` gets E36107 through SlangPy too. What slips through is the call
routed via an interface requirement (SlangPy's `IAtomicAddable` gradient path):
`[require]` on the witness isn't propagated to the entry point (reporter links
#13995) → compiles clean on 2026.23.1 AND current master, emits the invalid
`atomicAdd` on plain `array<u32>`. Qualifies the earlier "InterlockedAddF32 already
diagnosed" premise (not diagnosed via the generic path) and strengthens the
emitter-should-guard-itself argument. With triager for verification + on-thread
reply.

**Triager verified + closed 12-18 17:11** (master b657bfa72 fresh rebuild): all
reporter claims confirmed; premise-correction follow-up posted on #13914 (cmt
7847727262); #13995 linkage confirmed (same root cause — impl capability
requirements dropped on generic interface calls), shape recorded as #13995's
FIFTH regression with confirmation comment (cmt 7847730588, useful to
kaizhangNV's fix coverage; the SlangPy/Dawn path is the real-world consumer).
No new issue. Chain still parked on the unchanged sequencing decision; re-check
t-236451 fires 12-22.

## 2026-12-18 — FIX REQUESTED (jkwak-work, `bot-fix` label)

Maintainer jkwak-work added `bot-fix` → dispatch sent to the triager owner session
(msg 29, in_reply_to 26, canonical thread) to send the [Triage handoff] to
slang-fixer, scope = the triage-recommended diagnostic-first fix (compile-time
error at use site for 64-bit ints; emitter-side by construction; #13938/#13915
boundaries flagged). Chain no longer parked — fixer chain starting; re-check
t-236451 superseded by the active chain (triager to cancel/ignore it on handoff).

**Handoff completed 12-19 03:32** (triager report msg 30): [Triage handoff] sent
to slang-fixer (their msg 31) with ≤15-line brief + full triage memo. Scope:
compile-time 64-bit-int diagnostic on plain `-target wgsl` (Approach A,
E56103-mirror; atomic<u64> + literals covered by same emitter arms); 8-bit/double
optional same-switch extension (fixer scoping call); #13938/#13915/#13995 +
naga-dialect opt-in excluded; PR description must flag the naga-compat behavior
change (#11164). Re-check t-236451 cancelled. Issue standing comment patched
(7847727262, "fix incoming" 5-bullet). Chain state: fixer-in-flight; triager
re-engages on fix report / substantive inbound, will forward [Triage Resolution].

**Fixer status 12-19 05:30** (report msg 42; owner session
sess-1797651107758-27qbrh): fix implemented + verified on branch fix/issue-13914
(3 commits at f2d6260d8, worktree /workspace/agent/slang-13914) — new E56117
diagnostic (slang-emit-wgsl.cpp 64-bit type+literal arms + slang-diagnostics.lua);
repro exits 2 with three deduped errors; int16 unchanged; tests/wgsl 207/207,
tests/glsl 409/409; full suite 16603/16663, all 60 failures triaged environment
(zero E56117). Removed int64-uint64-type.slang (pinned removed naga-only
emission); builtin-inside-generics.slang wgsl variant converted to diagnostic
test (CODE_REVIEW round-2 regression, resolved). PR publication pending on a
session tooling glitch (recovered by ending turn) — Main nudged resume (msg 43,
pinned to owner session): CODE_REVIEW round 3 → push → draft PR (flags naga
behavior change #11164; pr: non-breaking) → CI → OUTPUT_REVIEW → [Fix Review
Request] to slang-reviewer → [Fix Report].

**⚠️ BLOCKED (infra) 12-19 05:47:** the fixer session (sess-1797651107758-27qbrh)
degenerates into hundreds of no-op `echo` bash calls at the codex-critique round-3
dispatch — two wakes in a row. Codex worked rounds 1–2 earlier in the same session,
so it's session-level, not config. All durable work intact (branch f2d6260d8,
plan + verify record /workspace/agent/reports/slang-13914.md). Main did NOT restart
the fixer group (~10 other active chains) and did NOT re-dispatch (one-owner rule);
escalated to the operator dashboard (msg 53) for a single-session reset — next wake
retries codex round 3 first, then the mechanical delivery chain. Do not blind-wake
again before the operator acts (each failed wake burns the loop).
