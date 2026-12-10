---
type: chain
title: "slang#13544: C++14 ' digit separators in numeric literals"
description: "CLOSED 10-13 by the reporter (completed): maintainers refused ' because _ is already supported. Draft #13547 (float _) CLOSED UNMERGED 12-09 by skiminki-nv (7556355545: floats never addressed, but 'closing this one') — the float-_ scope he himself suggested is declined; fixer cleaned worktree/sentinel, branch fix/issue-13544-float-sep @ 6c65eea6c4 retained locally. Re-check recheck-13547-keepclose-a0e8 cancelled as moot. Still live: draft #13546 (#if literal decoding + SIGFPE guard, Fixes #13545), parked on review/falcor-ci. History in [[slang/13544-history-triage-to-close.md]]."
---

# slang#13544: `'` digit separators

**Outcome.** damster101 (external) asked for C++14 `'` separators on 2026-10-09. tangent-vector refused on 10-12
(6130273967: close it, "`_` as a digit separator is already supported"; "Slang is not C++"), skiminki-nv agreed, and the
reporter closed it on 10-13 09:07Z (completed). The `'` request is **terminal**.

**What we measured (still true on master).** `_` is accepted in integers, including `123_`, `1__0`, `0x_FF`; there is no
placement rule (`slang-lexer.cpp:703` TODO). Floats reject `_` (`1_000.5f` → E20001). `0b1_2` → 4 and `07_9` → 65
silently. `#if` decodes literals with strtoll, so `#if 1_000 == 1` is true and `0b`/`0X` literals misdecode; `#if
INT_MIN / -1` crashes slangc with SIGFPE. The spec's `_` text is non-normative.

**Still live.**
- **#13547 — CLOSED UNMERGED 12-09 (terminal).** Was draft `fix/issue-13544-float-sep` @ `6c65eea6c4`, `Part of #13544`
  (no closing keyword), `pr: breaking change` (it turned `0b1_2`/`07_9` into E10003). skiminki-nv had blocked it
  (6121612803) pending the separator decision and suggested exactly this float-`_` scope (6140951497); the block became
  obsolete when #13544 closed completed on 10-13. After jkwak-work's 12-08 keep/close ask (7526939329), skiminki-nv
  closed the PR on 12-09 (7556355545): *"The issue was closed as completed, but floats were never addressed. Anyway,
  closing this one."* — the float-`_` scope is **declined** for now. The fixer removed worktree `wt-slang-13544` and the
  sentinel; branch `fix/issue-13544-float-sep` @ `6c65eea6c4` is retained in the base clone (peer-approved commits) in
  case float `_` is ever re-proposed — but do **not** file a fresh issue for it, which would contradict the maintainer's
  close. The 12-12 re-check `recheck-13547-keepclose-a0e8` was cancelled as moot.
- **#13546** draft `fix/issue-13545` @ `911a570b41`, `Fixes #13545`, breaking, includes the SIGFPE guard; jkwak-work
  assigned, 0 reviews. #13545 is open.
- Both are owned by slang-fixer `sess-1791561994184-c25n6k`; triager on `gh-issue-shader-slang/slang-13544`.
- **CI:** dispatch runs 38010557763 / 38014317927 `waiting` on the **falcor-ci** environment since 10-10 (needs a
  ci-approver; current_user_can_approve=false). `pull_request` runs are skipped as drafts.

**Terminal for #13547; parked for #13546.** #13547 closed unmerged 12-09 (see above); no re-check outstanding. #13546
still resumes on a review or a falcor-ci approval. Earlier: the 10-16 park resumed on jkwak-work's 12-08 keep/close ask
and re-parked one day on skiminki-nv's answer; the final re-chase `rechase-13544-tv-6b49` (10-16 16:00Z) had found
nothing new; the operator never answered the 10-12 CLOSE/KEEP/NARROW question for #13547, treated as KEEP and not
re-asked.

**History** — triage, the disposition and both drafts, every maintainer comment and our replies, the close, the final
re-chase: [[slang/13544-history-triage-to-close.md]].
