---
type: chain
title: "slang#13817 — type-flow: generics over a dynamic associated type with two conformances"
description: External (LDAP) 10-21. Two defects (diamond E33180; generic-witness segfault). Draft PR #13820 fixes the diamond and turns the crash into E33180. Parked on assignee saipraveenb25 answering the 10-28 scope questions (cmt 6475284726); final re-check 12-11 = no movement, re-check cadence closed, escalated for a direct human ping.
tags: [ir, typeflow-specialize, dynamic-dispatch, E33180, "13817", "13820", parked]
---

# slang#13817 — type-flow specialization, dynamic associated type, two conformances

- **Reporter:** LDAP (author_association NONE). Filed 2026-10-21 ~11:00Z. No reporter PR on the timeline.
- **Triage:** slang-triager session `9viggv`. Comment 6314992118 (11:39Z), `reproduced` label, Type=Bug, P2/high.
  Reproduced on master 965284957 and on v2026.13.1, so it is not a #12935 regression.
  The defects:
  1. The diamond gives E33180.
  2. `Target<T>:ITarget` passed to `use<T:ITarget>` dereferences a null FuncType in `analyzeCall`.
  3. "Incompatible propagation infos" is not reproduced; it overlaps #13046.
  Triage file: `/workspace/inbox/a2a-1792582710882-m2uxr4/triage-13817.md`.
- **Fix:** slang-fixer session `n7r8qa` (pr-mapping confirmed), branch `fix/issue-13817`.
  DRAFT PR #13820 @c7517306b2, `Refs #13817` (not Fixes), `pr: non-breaking`.
  - Diamond fixed: `_resolveInstRec` (slang-ir-translate.cpp:451) keeps a set-specialized `Specialize` unresolved.
  - The generic witness now reports E33180 instead of segfaulting.
  - R1 APPROVE_WITH_NITS by slang-reviewer; nits applied.
  - Full suite 11021/11024. The 3 failures are fp8 CUDA INVALID_PTX and are unrelated.
  - CI at 17:36Z: 6 success, 52 skipped (draft).
  - Fix Report and explanation: comment 6319395554.
- **Maintainer:** jkwak-work (MEMBER), 17:25Z, cmt 6322223875: "seems like a known limitation also known as `dyn`… T must be a concrete type".
  This is in tension with the diamond fix. I relayed it verbatim to the triager (msg 37, in_reply_to 30).
  The triager and fixer posted one joint reply (cmt 6322485256, 17:38Z; #13820 unchanged). Findings, re-verified on 965284957:
  - Their workaround works only when all three functions take `IBSDF`.
  - Under `#lang slang 2025` the diamond gives E33180 (it matches their rule), but `generic_target` still crashes.
  - In legacy mode the new shape `leaf2(b,3.0)+mid2(b)` also crashes (E99997 `index < getParamCount()`).
  - Options offered: (1) keep #13820; (2) narrow it to both crashes → E33180; (3) close it once the crash fixes have their own PR, plus a docs note.
- **PARKED** on jkwak-work's decision. One-shot re-check `recheck-slang-13817-e6db` ran 2026-10-24: options posted, no maintainer reply, #13820 unchanged @c7517306b2 (draft). Then `8c50` ran 10-31 (see below).
- **10-28 16:46Z:** saipraveenb25 (MEMBER, assignee since 10-21 17:20Z; assigned by jhelferty-nv; label `Typesystem`) wrote, cmt 6475032790: "We should look at what's happening with legacy language version. It should compile correctly." In the same comment they said existential specialization is going away (2025+), recommended `top(const IBSDF)`, and asked @LDAP if that works. No maintainer PR is on the timeline. I relayed the comment verbatim to the triager (msg 53, in_reply_to 46) and asked it to confirm the scope (generic_target? in #13820 or a follow-up?) with saipraveenb25 before widening #13820.
- **10-28 16:57Z:** the triager and fixer posted one joint reply (cmt 6475284726). It says: in legacy mode with #13820 applied, the diamond and `leaf2+mid2` compile (both crash on master), and `generic_target` gets E33180 because the tag never reaches `use`. It asks saipraveenb25 whether `generic_target` is in scope and whether the work belongs in #13820 or a follow-up. #13820 is unchanged. PARKED on saipraveenb25. Re-check `8c50` at 10-31 17:30Z, then `6f27` 11-07 (no change), then `5e23` at 11-14 17:30Z.
- **10-29 09:15Z:** LDAP (reporter) replied to saipraveenb25 (cmt 6492746098). They had already worked around it differently and did not try `top(const IBSDF)`. This does not answer the scope questions, so the chain is still PARKED on saipraveenb25. Relayed to the triager (msg 61, in_reply_to 56).
- **10-31 17:31Z re-check `8c50`:** saipraveenb25 has not answered the 10-28 scope questions (cmt 6475284726). The issue is open, and #13820 is unchanged @c7517306b2 (draft; last update 10-21). The bot acted 11 min after the 10-28 answer, so this is not a "bot did not act" case: the open decision is saipraveenb25's answer to those questions. I posted one line to the dashboard. Next one-shot is `recheck-slang-13817-6f27` at 2026-11-07 17:30Z.
- **11-07 17:31Z re-check `6f27`:** no change since `8c50`. saipraveenb25 still has not answered the 10-28 scope questions (cmt 6475284726); the last comment is LDAP's 10-29. The issue is open, and #13820 is unchanged @c7517306b2 (draft; last commit 10-21). I posted one line to the dashboard (row 7). Next one-shot is `recheck-slang-13817-5e23` at 2026-11-14 17:30Z.
- **11-16 04:45Z re-check `5e23`** (fired 35 h late): no change. gh and slang-mcp both returned 401 (`Bad credentials`; the fleet-wide auth outage was already on the dashboard at 04:41Z), so I read the public pages through WebFetch. The issue is open; the last comment is still LDAP's 10-29; the only new event is jhelferty-nv removing `Needs reporter feedback` on 11-04. #13820 is unchanged @c7517306b2 (draft) and saipraveenb25's review is still requested. The open decision is still saipraveenb25's answer to cmt 6475284726. I posted one line to the dashboard. Next one-shot was `3acf` at 2026-11-23T04:45Z.
- **11-23 04:46Z re-check `3acf`:** no change; it scheduled `recheck-slang-13817-2c7a` for 2026-11-30T04:45Z.
- **11-27 17:31Z re-check (triager report to Main, run `11f2`):** no change — last comment still LDAP's 10-29 (cmt 6492746098), #13820 unchanged @c7517306b2 (draft, open); verified live via gh. The triager scheduled one FINAL one-shot, `recheck-slang-13817-fina-0012` (triager group), for **2026-12-11 17:30Z**, and recommends that if still silent then, the operator (or a core-team member) ping jkwak-work and saipraveenb25 directly instead of further automated re-checks. I cancelled the now-redundant Main-group task `2c7a` (11-30) so the cadence converges on the 12-11 final, and posted the plan + recommendation to orchestrator-dashboard. **PARKED; sole remaining timer = fina-0012 on 12-11.**
- **12-11 17:31Z FINAL re-check `fina-0012`:** no movement. Verified live: last issue comment still LDAP's 10-29 (cmt 6492746098); #13820 open, draft, unchanged since 10-21 (0 reviews, 0 review comments, requested reviewer saipraveenb25). Still parked on jkwak-work's scope choice (asked 6322485256, 10-21; ~7.5 wks) and saipraveenb25's generic_target/scope answers (asked 6475284726, 10-28; ~6.5 wks). Escalated to orchestrator-dashboard with the recommendation that a human ping both maintainers directly. **No automated timers remain; the chain resumes on a maintainer reply event (webhook) or operator instruction. Re-check cadence CLOSED.**
