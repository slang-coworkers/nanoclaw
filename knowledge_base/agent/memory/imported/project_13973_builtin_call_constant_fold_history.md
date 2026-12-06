---
type: project
name: project_13973_builtin_call_constant_fold_history
description: "TERMINAL history of the slang#13973 / PR #13975 constant-fold chain and its fan-out (#13978/#13984, #13983/#13988, #13985/#13993, #13986/#13991, filed-only #13989/#13990/#13994), 10-28 → 12-04. Compressed to a terminal record 2026-12-06: family closed by maintainer takeover (merged #14747, #14856) except #13975 (maintainer-owned review) and #13989/#13990 (filed-only)."
---

# slang#13973 / PR #13975: terminal history (2026-10-28 → 12-04)

Current state, decisions and lessons: [[project_13973_builtin_call_constant_fold]].
Fan-out records: [[project_13983_abs_unsigned_spirv_llvm_identity]],
[[project_13985_uint64_loop_trip_count_signed]], [[project_13986_int64_min_div_neg1_sigfpe]].

## Timeline (compressed 2026-12-06; full 10-28 hour-by-hour detail is gone)

- **10-28**: issue opened (andy-slater) → triaged bug/medium/P2, reproduced on master
  3218a7612 → fixer + draft **PR #13975** (Approach A) → **PARKED 17:38Z** by jhelferty-nv
  (design-first gate per tangent-vector; R1 REQUEST_CHANGES recorded, remedy held). Fan-out
  chains: **#13978** (uint64 signed compare → draft #13984), **#13983** (`abs(uint)` →
  SAbs → draft #13988), **#13985** (uint64 loop trip count → draft #13993), **#13986**
  (INT64_MIN / -1 SIGFPE → draft #13991); **#13989** (8/16-bit `abs` no-compile),
  **#13990** (`abs(INT_MIN)` UB), **#13994** (SPIRV-Tools CCP SIGFPE) held filed-only
  (fan-out control). 22:41Z all drafts verified; operator told.
- **11-02**: **#13988 MERGED** by jkwak-work (e6718350f) → #13983 closed; the fixer's
  standing note: #13975 must rebase over it when it un-parks.
- **11-04 + 11-11 re-checks**: no activity anywhere; chain moved to the task-hygiene
  parked register, no more timers. 11-04 jhelferty-nv on #13986: don't fold INT64_MIN / -1
  (like divide by zero) — relayed; fixer's two questions parked.
- **11-16 → 11-20 maintainer takeover wave** (skiminki-nv): self-assigned #13994
  ("planning to overhaul integer constant folding in IR SCCP"), then "I'll take this
  one" on #13973, then **took draft #13975 itself** ("I'll grab this one", tangent-vector
  requested as reviewer) — read: NOT superseded, the maintainer is taking the existing
  draft through review; fixer stands down, park honored. 11-20 #13994 repro fulfilled:
  triager posted scalar .spvasm repro matrix (cmt 7043508138) pinning the pinned
  spirv-opt SIGFPE; **new adjacent upstream bug found**: OpSMod(100,-1) misfolds to -1
  (spec-correct 0) in SPIRV-Tools main — sign-adjust lacks a `result != 0` guard; never
  filed upstream (needs operator + gateway credential; KhronosGroup app_not_connected).
- **11-24**: skiminki-nv analyzed #13985: AST loop-count inference misreads
  `0xFFFFFFFFFFFFFFFFull` (warning only); loop **deletion** is the IR-level issue tracked
  by #13978 — takeover pattern predicted our drafts would be superseded.
- **11-30 TERMINAL**: skiminki-nv's **PR #14747** ("ir-sccp: Use MathIntOps for integer
  comparisons") MERGED → **#13978 + #13985 CLOSED**; our parked draft **#13984 closed
  superseded** with pointer comment (verified live); #13991/#13993 already closed
  superseded via #14509/#13985-close. Merge-order follow-ups all moot.
- **12-04 TERMINAL (#13994)**: maintainer reported upstream fixed and asked for a
  submodule-bump PR → fixer delivered same day: spirv-tools 340b4c41→4032a7e1 (upstream
  fix 5c327213, SPIRV-Tools PR 7051) + `tests/bugs/gh-13994-spirv-sigfpe.slang`;
  APPROVE_WITH_NITS applied; maintainer un-drafted and requested his own reviewers; **PR
  #14856 MERGED 21:08Z** (a38c71b3), issue auto-closed. Zero unresolved findings.

## Scoreboard

| Chain | Outcome |
|---|---|
| #13973 / PR #13975 | draft taken over by skiminki-nv 11-20; in maintainer review — not ours to push |
| #13983 / PR #13988 | MERGED 11-02 (e6718350f); issue closed |
| #13978 / PR #13984 | closed superseded by merged #14747 (11-30) |
| #13985 / PR #13993 | closed via #14747; #13993 closed superseded |
| #13986 / PR #13991 | closed superseded via #14509 (11-19) |
| #13994 / PR #14856 | MERGED 12-04 (a38c71b3); issue closed |
| #13989 / #13990 | filed-only, no comments; dispositioned separately |

## Durable lessons (beyond the state page)

- **The takeover pattern**: a maintainer announcing an overhaul of the bug class predicts
  supersession of our parked drafts in that class — assess overlap before investing more
  review effort (predicted 11-24 for #13984, played out exactly 11-30 via #14747; earlier
  instances superseded #13991/#13993 via #14509).
- **A maintainer taking our draft PR is not supersession** — he may walk the existing
  draft through review (#13975, 11-20). Fixer stands down, park honored, and the recorded
  R1 remedy stays available if he asks.
- An upstream (non-fleet-repo) repro can surface **adjacent upstream bugs** worth
  recording even when they can't be filed (OpSMod(100,-1) → -1, SPIRV-Tools) — cite them
  as plain text, never as cross-repo links.
- Arc worth reusing (#13994): maintainer repro ask → triager repro matrix → maintainer
  fixes upstream himself → fixer PR same day → nits applied → maintainer un-draft +
  approvals → merge. Zero unresolved findings.
