---
type: project
title: "slang#14420 — dead-store removal drops a store that a NoSideEffect callee reads"
description: "HELD (rung 4) 11-09: maintainer-filed (jhelferty-nv, MEMBER, via Cursor), self-assigned 1 s after filing, with its own fix direction tied to #14346's isCallerExclusiveRoot. No dispatch, no bot post."
---

**2026-11-09 17:22Z, `issue_opened`.** Live read at routing time: OPEN, 0 comments, no labels,
assignee jhelferty-nv (self-assigned 17:22:38Z, 2 s after filing; `.assigner` = jhelferty-nv). No
other jhelferty-nv filings today, so not a batch. `grep -rl 14420 memory/slang/` had no hits.

**What it reports.** `tryRemoveRedundantStore` (`slang-ir-redundancy-removal.cpp`) asks
`canInstHaveSideEffectAtAddress` about the instructions between two stores. For a call, that skips a
callee where `doesCalleeHaveSideEffect` is false. `propagateFuncProperties` does not check load
operands, so a function that reads groupshared memory is still marked `NoSideEffect`. Result:
`*p = v; readSh(i); *p = 2;` loses `*p = v` on CUDA/SPIR-V/Metal when `p` is a pointer parameter.
Suggested fix: a read-side check for dead-store removal (treat a non-`ReadNone` callee as a possible
reader when the callee can reach the root), reusing `isCallerExclusiveRoot` from #14346.

**Why held.** Rung 4 of
[feedback_issue_opened_webhook_is_not_evidence_the_issue_is_new](../imported/feedback_issue_opened_webhook_is_not_evidence_the_issue_is_new.md):
a self-assigned maintainer plan with its own fix direction. Same author and shape as #13838.

**Related chains.** #14346 (human fork PR, shepherd jhelferty-nv) is OPEN, non-draft, head
`05c227c689`; it touches `slang-ir-util.cpp` only and does not fix this case. Our draft #13421
(`c42049e18f`, chain [13409](13409-metal-groupshared-barrier-forwarding.md)) also touches
`slang-ir-util.cpp` and has a `groupshared-read-in-pure-callee` test. It does not touch
`slang-ir-redundancy-removal.cpp`. Not checked whether it changes this repro's output.

**Resume on:** an @nv-slang-bot mention, an operator ask, or the issue being unassigned.

**2026-12-16 04:44Z — TERMINAL (external-pr).** jhelferty-nv closed the issue ("It looks lke this was
probably fixed by #14809. Closing.") and closed our draft #14521 unmerged 33 s later. #14809 = "Access
class fields through the class reference" (csyonghe, merged 2026-12-03) — a human fix, independent of
our call-channel approach. Triager dispatched (fresh session on the canonical thread) for a
supersede-pointer comment on #14521. The bot-filed residual [#14524](14524-dse-store-read-by-resource-content-load.md)
(resource-content-load dead-store, NOT fixed by #14521) was sent to its 14524 fixer owner
(sess-1794899550501-i6th8k, landed seq 58) to re-verify against master-with-#14809. Supervisor state
journaled `external-pr: closed-by-maintainer`.

**Closure artifacts (04:49-50Z).** Triager posted the supersession comment on #14521
(issuecomment-7759617999): #14809 uses none of our diff — independent approach (class refs through
object reference + its own `canCallAccessAddress` DSE guard, commit d6d06ed, gating isCallerExclusiveRoot
+ ReadNone-callee — same mechanism as ours, independently written). The 14420 fixer session reported
terminal and cleaned wt-slang-14420 (branch fix/issue-14420 retained). **Second residual found: #13466**
(bot-filed 10-06, assigned kaizhangNV, OPEN) — its regression test lived only in closed #14521; triager
hypothesizes #14809's guard covers it. Add-on dispatched (04:58Z, pinned to the same i6th8k session on
the 14524 thread) to run the #13466 repro on the same master build and report both outcomes; if fixed,
evidence comment on #13466 citing #14809, closing stays maintainer-side.

**12-16 outcomes.** (a) The add-on pin FELL THROUGH to the 14420-cleanup fixer session (msg-28 sender —
this turn's batch also carried a fixer inbound, so the reply edge outranked the pin; 11th occurrence,
see the in_reply_to learning) — it ran BOTH repros while i6th8k independently ran the original 14524
task: duplicate re-verify work + a duplicate #14524 evidence comment (7760301998; deletion dispatched
to its author 05:45Z). (b) **#13466 FIXED on master** 81fe0d142 — 3/3 GPU lanes pass, evidence comment
[7760294900](https://github.com/shader-slang/slang/issues/13466#issuecomment-7760294900); journaled
`external-pr: fixed-by-#14809`, issue left open for kaizhangNV to close. (c) **#14524 NOT fixed**
(cross-verified by both sessions) — detail in the
[14524 record](14524-dse-store-read-by-resource-content-load.md).
