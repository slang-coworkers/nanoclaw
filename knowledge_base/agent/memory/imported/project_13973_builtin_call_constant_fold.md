---
type: project
name: project_13973_builtin_call_constant_fold
description: "slang#13973 (andy-slater, external, 10-28): max/min/abs/clamp on compile-time constants are not constant-folded. Draft PR #13975 PARKED on maintainer language design, then TAKEN OVER by skiminki-nv 11-20 (in his review — not ours to push). Fan-out: #13983/#13988 MERGED 11-02; #13978/#13985 closed via merged #14747 (11-30, our #13984 superseded); #13986/#13991 + #13985/#13993 closed superseded; #13994 fixed via merged PR #14856 (12-04, submodule bump + regression test); #13989/#13990 filed-only. Terminal — nothing bot-actionable. Dated log in _history."
---

# slang#13973: built-in calls on compile-time constants are not folded

Dated log (ids, heads, review files, every forward): [[project_13973_builtin_call_constant_fold_history]].
Fan-out records: [[project_13983_abs_unsigned_spirv_llvm_identity]], [[project_13985_uint64_loop_trip_count_signed]],
[[project_13986_int64_min_div_neg1_sigfpe]]. Human-owned overlap: [[project_13954_int_constant_fold_no_narrowing]].
New dated entries go in the history page, not here.

## The bug and the chosen fix

`int arr[max(A, B) + 2];` with `static const int` operands gives E39999 + E30071; so do `min`, `abs`, `clamp`,
`[numthreads(max(A,B),1,1)]` and a used `static const N = max(..)`. `?:` and arithmetic fold. All targets.
Cause (triager; Main verified slang-check-expr.cpp:2490-2496 @3218a7612): `tryConstantFoldExpr` returns early for a
callee with no `IntrinsicOpModifier`, and these are core-module functions with bodies (no `kIROp_Max`).
Related: #8235 (swizzle gap, open), #12651 (unary `+` fold, the precedent), #4236 (user constexpr, closed).

**Approach A** (PR #13975): an opt-in `[__constantFoldAs(op)]` marker on the scalar `__BuiltinIntegerType`
overloads plus appended `BuiltinOperationKind` Min/Max/Abs/Clamp; signedness comes from the result type.
Rejected: B, name-based dispatch (hard-codes names); C, general compile-time evaluation of pure functions (a redesign).
`abs` of an unsigned value is left unfolded, because backends disagree (#13983).

## Current state (updated 12-04; was checked live at each milestone)

| Issue | Outcome |
|---|---|
| #13973 / PR #13975 | draft taken over by skiminki-nv 11-20 ("I'll grab this one"); he walks the existing draft through review — fixer stands down, R1 remedy available if asked |
| #13978 / PR #13984 | **closed superseded** by skiminki-nv's merged **#14747** (MathIntOps at the IR comparison primitive, 11-30) |
| #13983 / PR #13988 | **MERGED** 11-02 (e6718350f); issue closed |
| #13985 / PR #13993 | closed via #14747; #13993 closed superseded |
| #13986 / PR #13991 | closed superseded via #14509 |
| #13994 / PR #14856 | **MERGED 12-04** (a38c71b3): spirv-tools submodule bump past upstream fix 5c327213 + `tests/bugs/gh-13994-spirv-sigfpe.slang` |
| #13989 / #13990 | filed-only, no comments, dispositioned separately |

**Timers: none.** The 11-04 / FINAL 11-11 re-checks found no activity and the chain moved to the
task-hygiene parked register; it resumes only on a webhook (e.g. skiminki-nv reviewing #13975)
or an operator "unpark". Milestone detail and durable lessons: the history page's Timeline.

## Pending decisions

None actionable. Former operator asks are moot: the use-case post and the #13954 takeover
(maintainer took the chain himself), the #13994 upstream filing (delivered as merged PR
#14856), and the E30510 breaking-change question (#13993 closed superseded). #13989/#13990
stay filed-only; skiminki-nv's IR-SCCP overhaul may cover them — re-check only if a webhook
lands on their threads.

**#13975 R1, to apply only if Approach A survives:** M1 bump `k_min/k_maxSupportedModuleVersion` 37→38
(slang-ir.h:2254; the new AST class shifts serialized `ASTNodeType` tags; precedent #13406); G1 operand-conversion test;
G2 GLSL-input test; G3 Risk line (generic `max(K,1ull)` = #13978; spec-constant `max(FOO,1)` E99999 matches master's
`FOO+1`); G4 diagnose `[__constantFoldAs(99)]`; N1–N4. `remedy-r1.patch` is with the fixer.

## Decisions and lessons

- A maintainer deferral ("understand the long-term language design first") is a gate, not a grant or a refusal
  ([[feedback_reopen_not_release_parked_feature]]). Keep the PR a draft and push nothing; record review rounds and apply none of them.
  Main posts nothing on a maintainer-held design item (precedent #13971).
- **Fan-out control.** With 4 bot PRs already in flight for one chain's shepherds, Main held the lower-severity finds
  (a loud compile error, an edge-case UB) as filed-only. Silent miscompiles and crashes got chains.
- Standing rule given to the triager: filing a verified, deduped bug needs no Main go-ahead; fan-out to the fixer is
  still reported.
- **Human-owned overlap (#13954, jkwak-work):** cite it as a partial overlap or a merge prerequisite (the backlink
  is enough). Never comment on it, never say "fixes", and never take it without the operator. The reviewer's request
  to comment there was declined.
- An external-repo filing (upstream SPIRV-Tools) is the operator's call. File a Slang tracking issue only, with no
  links to the other repo ([[feedback_no_gratuitous_cross_repo_links.md]]).
- A reviewer's "Maintainer direction: none" goes stale when a maintainer comment lands mid-review; correct the reviewer.
- A `send_message` that fails with `database is locked` writes no row; re-send it.
