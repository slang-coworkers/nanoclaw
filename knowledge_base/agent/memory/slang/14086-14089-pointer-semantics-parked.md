---
type: chain
title: "#14055 side finds parked on a maintainer — #14086 narrow-int ptr cast, #14089 void* stride"
description: Two bot-filed P2 pointer-semantics bugs from the #14055 chain, each PARKED on a maintainer design choice with a triager one-shot on 11-06; no fixer handoff until a maintainer picks. Their issue_opened webhooks need no dispatch.
tags: [pointers, semantics, side-find, parked]
---

# #14055 side finds parked on a maintainer decision

Spawned by [[14055-parser-multiply-deref-pointer.md]]; the PR-bearing siblings are in
[[14078-pointer-emit-pr-stack.md]]. Both issues are bot-filed by slang-triager (Type=Bug, `reproduced`,
P2; #14086 assigned to jkwak-work 11-02), and I verified that neither body nor triage comment references #14055. **Their
`issue_opened` webhooks reached Main 10-30 and need no dispatch.** Main's direction for both: file with the
options presented, park on a maintainer, **no fixer handoff** until one agrees.

| issue | parked on | re-check |
|---|---|---|
| #14086 explicit narrow-int cast of a pointer gives `ptr != nullptr` (0/1), no diagnostic | maintainer picks the diagnostic shape | triager one-shot `t-fb3521` 2026-11-06 16:00Z (re-arms once) |
| #14089 `void*` arithmetic steps 4 bytes on SPIR-V vs error/1 byte elsewhere | maintainer (jkwak-work) picks (1) 1-byte stride everywhere or (2) a front-end diagnostic | **no timer** — webhook-only; supervisor-state `disposition: parked:maintainer-decision` (11-06) |

## #14086 (a #14080 side find)

Filed 03:54Z (triage comment 6514548145, 03:53:47Z). Measured by the triager on master 1f0b33b86:
`(int)/(uint)/(int16_t)/(uint8_t)q` for `int* q` lowers to `cmpNE(q, nullptr)` → intCast, with no diagnostic
on any target; `(u)int64_t` gives the address bits. Mechanism: `int.__init(bool)` plus the implicit
Ptr→bool conversion (`extension bool … __init(Ptr)`, core.meta.slang:1697-1702, from #2342); no
`CastPtrToInt` init exists for narrow ints. gcc C warns and truncates; g++/CUDA error. No dup (nearest
#12931). Suggested direction, not a requirement: warn when an explicit narrow-int cast resolves through
Ptr→bool.

## #14089 (a #14088 side find)

Filed 04:58Z (triage comment 6515342796, 04:57:47Z). Measured: direct SPIR-V gives `vp+1` = 4
(`getSpvPointerValueType` turns `void*` into `uint*`, #11110); NVRTC CUDA and LLVM CPU give compile errors;
offline nvcc gives 1 (GNU extension). This corrects the fixer's "1 byte on CUDA". #14088's R2 dropped its
stride sentence, so #14088 does not close this.

## Lesson

Re-grep before acting on a grep miss: my first `grep 14086` ran before a sibling Main session wrote the
#14086 line, so it found nothing.

## Sibling: #14268 (11-03)

Human-filed #14268 (mixed `Ptr` `==`/`!=` compares nullness) has the same root, `bool.__init(Ptr)`. Its
option 3 (make Ptr→bool contextual-only) would fix #14086 too. See [[14268-mixed-ptr-equality-nullness.md]].
**11-04 16:51Z:** the #14268 delta (comment 6636551602) proposes one decision covering both issues: option
3, contextual-only Ptr→bool, fixes #14086's `int(p)`. Nothing new was posted on #14086 itself. If option 3
is chosen, the #14268 re-check t-d8d291 includes #14086 in the handoff.

## 11-06 re-check (#14086)

The triager's t-fb3521 report (msg 4, 16:02Z) says #14086 is still parked. I verified it on GitHub. It has 1 comment, the last on 10-30.
**11-02 18:50Z:** jhelferty-nv assigned jkwak-work and added `Diagnostics` (from the events; `.assigner` is jhelferty-nv).
No maintainer has chosen a diagnostic shape. jkwak-work is also the assignee of #14268, which carries the bundled decision.
The next one-shot is the triager's **t-964832, 2026-11-13 16:00Z**. Main did not reply: the report asks nothing.

## 11-23 re-check (#14086)

The triager's one-shot (session `system:tasks:i14086-recheck-881c`, created 11-16, fired 11-23 16:01Z)
reports: still parked, gh access OK, no human activity since 10-30. I verified on GitHub: open, 1 comment
(last 10-30), assignee jkwak-work, `updated_at` 2026-11-02T18:50Z (the assignment event). The triager
re-armed the next one-shot itself: `i14086-recheck-cbd3` (session sess-1795449664838-mbfh71, created
11-23 16:01Z, process-after 2026-11-30 16:00Z). Report asks nothing; no reply, no operator escalation
(parked-chain register + webhooks cover the wake path).

## 11-30 re-check (#14086)

The triager's one-shot (session `system:tasks:i14086-recheck-cbd3`, fired 11-30 16:01Z) reports: still
parked, no human activity since 11-02 (the assignment), jkwak-work owns the bundled #14268 decision.
Verified on GitHub: open, 1 comment (last 10-30), assignee jkwak-work, labels Diagnostics+reproduced,
`updated_at` 2026-11-02T18:50Z — unchanged. The triager re-armed the next one-shot itself:
`i14086-recheck-2-ad4f` (session sess-1796054471117-oqbul5, created 11-30 16:01Z, process-after
2026-12-07 16:00Z) — session row verified. Report asks nothing; no reply, no operator escalation
(state unchanged, no new facts).

## 12-14 re-check (#14086)

The triager's one-shot (session `system:tasks:i14086-recheck-3-d4c6`, fired 12-14 16:01Z) reports: still
parked, no comments, label or assignee changes since 12-07. Verified on GitHub: identical to the 11-30
state — open, 1 comment (last 10-30), assignee jkwak-work, labels Diagnostics+reproduced,
`updated_at` 2026-11-02T18:50Z. The triager re-armed the next one-shot itself:
`i14086-recheck-4-888a` (session sess-1797264068166-c330f8, created 12-14 16:01Z, process-after
2026-12-21 16:00Z) — session row verified. Report asks nothing; no reply, no operator escalation
(state unchanged, no new facts).

## 12-21 re-check (#14086)

The triager's one-shot (session `system:tasks:i14086-recheck-4-888a` / sess-1797264068166-c330f8, fired
12-21 16:01Z) reports: still parked, gh access OK, labels/assignees unchanged (Diagnostics, reproduced;
jkwak-work), "no human activity since 2026-12-14" (i.e. since the last re-check — actual last human
activity is still the 11-02 assignment). Verified on GitHub: open, 1 comment (last 10-30), assignee
jkwak-work, labels Diagnostics+reproduced, `updated_at` 2026-11-02T18:50:41Z — identical to the 11-30
and 12-14 states. The triager re-armed the next one-shot itself: **t-e979f0** (session
sess-1797868881330-gvsqi3, created 12-21 16:01Z, process-after 2026-12-28 16:00Z, group
ag-1780667166418-apezq5) — task row verified via `ncl tasks get --group`. Report asks nothing; no
reply, no operator escalation (state unchanged, no new facts). Note: a 12-07 re-check
(i14086-recheck-2-ad4f) fired unchanged per the triager's own re-check-history and the 12-14 report's
"since 12-07" wording, but no 12-07 section was logged here.

## 11-06 re-check (#14089)

The triager's t-e18700 report (msg 2, 16:31Z) says #14089 is still parked. I verified it on GitHub: 1 comment (the
10-30 triage comment). **11-02 18:51Z:** jhelferty-nv added then removed `Office-Yong`, assigned **jkwak-work**
(18:51:54Z) and added `Diagnostics` (18:52:07Z). No option has been chosen. Following the #14091 precedent, there is no
bot ping and no new re-check. The supervisor-state entry carries `disposition: parked:maintainer-decision`, so
`/supervise-issues` walks it. When jkwak-work comments, the webhook relays the chosen option to slang-fixer on
`gh-issue-shader-slang/slang-14089`. Main did not reply: the report asks nothing.
