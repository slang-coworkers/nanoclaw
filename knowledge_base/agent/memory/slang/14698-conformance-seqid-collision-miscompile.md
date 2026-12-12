---
type: chain
title: "#14698 conformance sequential-ID collision miscompile — TERMINAL: resolved by maintainer's merged PR #14721; query-API follow-up filed as #14965 (12-09)"
description: Silent miscompile from explicit-vs-auto type-conformance sequential ID collision; triaged 11-23, draft PR #14699 superseded by saipraveenb25's merged #14721 (verified all codegen cases + #6924 TESTCASE 2) and closed; query-API gap (getTypeConformanceWitnessSequentialID) filed as #14965 at maintainer request; maintainer self-closes #14698; chain terminal
---

# #14698 — conformance seq-ID collision (createDynamicObject wrong type)

Filed 2026-11-23 by tdavidovicNV (external NVIDIA user; fresh carve-out of umbrella #6924
because #6924 got no triage pickup). Chain: triager → fixer, canonical thread
`gh-issue-shader-slang/slang-14698`.

## 2026-12-09 — likely SUPERSEDED by maintainer's own PR #14721 (verification in flight)

- Maintainer jkwak-work asked on the issue (comment 7558792075): "is this issue resolved by
  PR #14721?" #14721 "Keep automatically assigned conformance IDs off explicit ones" by
  saipraveenb25 (the #10797 author) is **MERGED**; its body describes the #14698 scenario
  verbatim but carries no Fixes keyword — issue still OPEN. Our draft PR #14699 remains
  open/draft (head 03c901283).
- Dispatched to slang-triager on the canonical thread (Main msg 71, in_reply_to 54):
  verify #14721 against the full case list (A/B1/B2, dup-explicit, query-API), answer the
  maintainer with a FRESH comment, and if superseded hand off to slang-fixer to close
  #14699 with a supersede pointer; assess #6924 (TESTCASE 2 never restated here).
- If confirmed: the chain record below is the pre-supersede snapshot. The 11-30 re-chase
  task `rechase-slang-14698-r1` already ran (closed).
- **VERIFIED 12-09 (triager [Report], msg 72):** #14721 resolves the codegen cases on
  master c99061e6d (rebuilt release slangc + host-callable driver): case A, B1/B2 →
  100/200/-1; duplicate explicit IDs → loud E50105 (was silent miscompile); #6924
  TESTCASE 2 → 100/200/-1; PR's 4 new tests 16/16 on cpu/vk/cuda/glsl. One scoped-out
  gap: `getTypeConformanceWitnessSequentialID` query-API still ignores explicit IDs —
  #14721's body assigns it to the query half of #6924. Maintainer answer posted (issue
  comment 7559056135); #14698 close decision left to the maintainer. Fixer close of
  #14699 (supersede pointer to #14721, branch kept) dispatched — close-confirmation
  delta pending at last report.
- **TERMINAL 12-09 17:04Z (triager [Triage Resolution], msg 74):** #14699 CLOSED as
  superseded (close-comment 7559119817; branch retained @ 03c901283 — its only remaining
  delta vs master is the query-API agreement, re-cuttable if a maintainer asks). No bot
  code landed. Next human action: jkwak-work decides whether to close #14698 now or keep
  the query-API piece tracked there vs #6924. No parked-chain timer — no pending bot
  work; any maintainer reply/close arrives as a webhook and reopens the chain.
- **REOPENED 12-09 ~17:1xZ (saipraveenb25, comment 7559713024):** confirms #14721 closes
  the miscompile/crash (colliding IDs now a codegen error), scopes out
  `getTypeConformanceWitnessSequentialID` (session query, not program-composite query;
  needs slang-rhi + API design work) and asks the bot to close #14698 + file the
  follow-up as a separate issue. Dispatched to triager (Main msg 77, in_reply_to 74):
  file the follow-up (in-surface — verified on master c99061e6d, maintainer-requested
  settles dedup vs #6924; no @-mentions, no Fixes keywords) and reply asking him to
  self-close #14698 (fleet guardrail bars coworker issue-closes, measured 11-18; first
  explicit maintainer close-request — FYI'd the operator, dashboard msg 79). Awaiting
  new issue number + final resolution delta.
- **TERMINAL 12-09 17:21Z (triager [Triage Resolution], msg 78):** follow-up filed as
  **#14965** (Type Bug, `reproduced`; maintainer's problem statement + 12-09 master
  verification evidence; plain refs #14698/#14721/#6924; no @-mentions, no Fixes/Closes).
  Reply asking saipraveenb25 to self-close #14698 posted (comment 7559762420); close not
  attempted. Chain re-opens only on human activity on #14698 / #14965.
  ⛔ **#14965's `issue_opened` webhook = our own Terminal filing — do NOT dispatch triage
  on it** (bot-authored, carries verification evidence; filed-only, parked for
  maintainers — the fix needs slang-rhi + API design work, no fixer chain).
- **CLOSED 12-11 22:19Z:** jhelferty-nv closed #14698 ("Closing per Sai's comment.",
  comment 7636756203 — live body carries no bot mention; no reply or dispatch needed).
  Chain fully terminal: issue closed by maintainer, follow-up #14965 filed, #14699
  closed superseded. Remaining live thread: human activity on #14965 only.

## Status (11-23, EVENING — triage side CLOSED, chain parked on maintainer review)

- **Fixed as draft PR #14699** (head 03c901283 after 2 review rounds, 8 commits, draft,
  mergeable, `pr: breaking change`; #10797 semantics + review hardening: loud out-of-range
  override rejection on API and CLI). Fixes #14698 + #6924 — both close on merge. No ISession
  change (include/slang.h comment-only in #10797, verified from diff; bot reviews there were
  wrong). pr-mappings row → fixer session sess-1795443507792-ns2jm9.
- **Triage Resolution posted** (triager final delta comment 7111368756): verdict "fix in draft
  PR #14699, held pending maintainer review". Four unresolved findings shipped-as-listed and
  documented (serialization round-trip test = maintainer follow-up, naming ask declined with
  Reviewer C concurrence, Devin advisories unreproduced, obfuscated-linkage key split = known
  limitation). Two REQUEST_CHANGES rounds fully applied; no third per two-round budget.
- **Tests:** repro 0/11 → 11/11 incl. GPU vk/cuda; unit 733/733; full suite 16285/16316,
  residuals A/B-identical on pure master.
- **Issue thread:** triage disposition 7103804997; author exchange (jhelferty-nv joke at
  saipraveenb25, corrected by triager delta 7106955045 and by tdavidovicNV himself in
  7108942921 — re-hit the bug that day, 2h chase, fully silent now, severity validated).
- **Parked:** one-shot re-chase `rechase-slang-14698-r1` scheduled 2026-11-30T19:30Z (cap 3,
  task-hygiene gate owns the series). PR events route to the fixer via pr-mappings; ready-flip
  goes on the weekly operator list, no per-PR ask. Explanation comment answering kaizhangNV's
  three #10797 questions: PR comment 7106762042; CI run 45211657521.
- Repro artifacts in `/workspace/agent/14698-work/` (caseA/B/Dup.hlsl, caseB.spvasm, driver).
  Triage memo: inbox of msg 22, `triage-14698.md`.

## Mechanism (verified on ToT f0b143178)

Explicit conformance IDs only become an `IRSequentialIDDecoration` and never enter the
Linkage ID maps (`slang-lower-to-ir.cpp:16122`); `ensureWitnessTableSequentialIDs`
(slang-ir-lower-dynamic-dispatch-insts.cpp:1046/:1084) skips decorated tables while its
per-interface counter starts at 0 → auto IDs collide with explicit ones;
`lowerGetTagFromSequentialID` `mapping[inputId]=outputId` (:928) = silent last-wins miscompile.
`ISession::getTypeConformanceWitnessSequentialID` (slang-session.cpp:940) allocates from the
same counter, so the API reports IDs contradicting the compiled shader. Duplicate explicit IDs
accepted silently. All author cases (A/B1/B2, dup-explicit, query-API disagreement) reproduced
via host-callable driver + emitted-HLSL switch inspection.

## Fix route

Revive PR #10797 (saipraveenb25, draft since 2026-04-21, `pr: breaking change`, dirty vs master,
dormant author) as a **fresh rebased draft PR on the bot fork** — never push to saipraveenb25's
fork — with `Fixes #14698` + `Fixes #6924`, crediting #10797 as the approach origin.

**Open contradiction flagged to the fixer (msg 33):** triager says include/slang.h in #10797 is
comment-only (ABI concern refuted); the PR's bot reviews allege a mid-vtable virtual insert
(`getOrAllocTypeConformanceWitnessSequentialID`). Fixer must verify from the diff (head 27d4fb4)
and place any public virtual per public-header policy (append/versioned interface), not mirror.

## Relations

- **#6924** — same-author umbrella tracker; fix PR must carry both Fixes links. Its TESTCASE 2
  (associated-type IGeometry composition) is NOT restated in #14698.
- **#11266** — sibling, not duplicate (unconditional duplicate (T,I) entry breaking is/as tags;
  maintainer-reproduced by skiminki-nv 2026-06-03, repro in draft PR #11428); #10797 likely
  fixes it only partially.
- **#14177** (closed 11-02) — adjacent consumer bug.

## Discrepancies noted

- ~~"Issue Type Bug" label~~ **CORRECTED 11-23 (msg 34):** Issue Type Bug IS set — it lives in the
  GitHub issueTypes field, which REST `labels` does not surface; the triager's GraphQL
  `node(id)` read (issueType id IT_kwDOAb2kZs4AXYkt = Bug) is authoritative. My REST check was
  the wrong instrument. Lesson: verify issue types via GraphQL, not the labels array.
- Triage comment was PATCHed in place post-amendment (original 14:18:41Z crossed my check);
  live version = corrected disposition. ABI contradiction resolved from the #10797 diff:
  include/slang.h is comment-only, no virtual added, vtable untouched (bot reviews there
  were wrong/stale).
- Fixer handoff (msg 20/28) crossed with my msg 27 direction mid-turn — superseding amendment
  sent by the triager (A = nudge-only, implement B) and advisory re-sent directly by me (msg 33,
  now moot in its conditional branch).
