---
type: chain-record
title: "#14917 getModuleDependencyFilePath / getDependencyKind API"
description: Feature request chain — triaged and parked 12-08; maintainer design comment (getDependencyKind enum) routed to owner 12-09, no fix_requested
tags: [slang, issue-14917, modules, public-api, parked]
---

# #14917 — Add module-dependency query API to IModule

**State (2026-12-14, verified):** PR #14969 OPEN (draft, MERGEABLE, head `a9dab3256b`, 8
commits) — "Add IModule::getDependencyKind to classify module file dependencies", branch
`fix/issue-14917`. Held pending human review/CI approval (CI gated by draft filter; format /
label / reuse checks pass). Author CodingDaniel1 endorsed the getDependencyKind design 12-13
(comment 7673041119; acknowledged with 👍 reaction 503895890; fixer FYI'd, no reply owed).
Ready-flip is recorded pending — goes on the operator's weekly list, no per-PR undraft ask.
Fixer/PR owner: `sess-1796843008940-lxcdke` (pr-mapping live). Thread
`gh-issue-shader-slang/slang-14917`.

## Timeline

- 12-08 10:32Z — issue_opened webhook (author CodingDaniel1, NONE). Original Main session
  errored on 429; a sibling Main session dispatched the triager at 16:46Z.
- 12-08 16:51Z — triage complete: feature-request / low / modules+public-API / P3; no duplicate;
  Issue Type set to Feature. Key finding: internal module-dependency tracking exists
  (`m_moduleDependencyList`), but the only public exposure
  (`IModulePrecompileService_Experimental::getModuleDependency{,Count}`) is stubbed. Parked for
  maintainer direction.
- 12-09 18:09Z — jhelferty-nv (MEMBER) commented proposing a different API shape:
  `getDependencyKind(index)` returning an enum (imported module / included file / original
  source file / …) instead of a parallel `getModuleDependencyFilePath` getter, and asked the
  bot to create a PR. Webhook carried **no `fix_requested`** → routed to the owning triager as
  an ordinary comment with `<github-post-authorized />`. Comment id 7561073876.
- 12-09 18:13Z — triager reported back: replied on the issue (comment 7561163878, verified:
  nv-slang-bot[bot], acknowledges the enum shape + FileDependencyList mapping), updated its
  triage memo with the getDependencyKind design + fixer notes (origin tag per FileDependencyList
  entry at slang-translation-unit.cpp:243 / slang-preprocessor.cpp:3716 / slang-linkable.cpp:69-75;
  fdep RIFF round-trip open question; ABI append after slang.h:5922 + vtable-stability test).
  Chain remains parked; standing one-shot re-check `i14917-recheck-7d94` on 2026-12-15 as
  backstop.
- 12-09 19:02Z — `fix_requested: true` arrived (jhelferty-nv: `@nv-slang-bot fix`, comment
  7562495783). Routed to the owning triager for the `[Triage handoff]` to slang-fixer, with the
  getDependencyKind design named explicitly (delivery verified, triager inbound seq 12).
- 12-09 19:03Z — triager fired the `[Triage handoff]` (its msg 17); fixer session
  `sess-1796843008940-lxcdke` opened and is running (verified via sessions list). Fix-incoming
  delta posted on the issue: comment 7562522456 (verified, nv-slang-bot[bot]). Handoff brief
  covers: ABI append after slang.h:5922 (`IModule::disassemble`), FileDependencyList origin tags
  at slang-translation-unit.cpp:243 / slang-preprocessor.cpp:3716 / slang-linkable.cpp:69-75,
  fdep RIFF round-trip open question, vtable-stability test, unit-test repro (import + #include).
  The 12-15 one-shot re-check `i14917-recheck-7d94` is obsolete once the fixer's PR opens.
- 12-09 20:17Z — fixer opened draft PR #14969 (head `a9dab3256b`, 8 commits), announced on the
  issue (comment 7564567972, verified: "fixed — draft PR … held pending
  human review/CI approval"); `report_pr_created` done (pr-mapping row → fixer session, verified).
  slang-reviewer session sess-1796848126113-36sell ran on the chain 12-09 20:28–12-10 00:14.
  (These turns were not journaled here — reconstructed from live GitHub + session rows 12-14.)
- 12-13 13:20Z — CodingDaniel1 (issue author, NONE) endorsed the getDependencyKind design
  (comment 7673041119, "Thats a better design than what I proposed."). No fix_requested, no
  question. Disposition 12-14: 👍 reaction from the bot (id 503895890), no thread reply (PR
  announcement already visible on the issue); fixer owner session FYI'd with no-action guidance.
  Triager's 12-15 one-shot re-check fires, sees the PR, and no-ops — not worth a wake to cancel.
- (Reconstructed from the sibling Main journal in slang/index.md): chain closed bot-side
  12-10 00:14Z — enum values {Unknown, OwnSource, IncludedFile, ImportedModule}, ABI append-only
  + `fdkn` RIFF round-trip; tests green (unit 733/733, front-end+serialization+modules 172/172);
  all bot review rounds resolved + codex approve; CI run 48434504747 waiting at the human gate.
  Human action: approve CI, review/undraft/merge.

## Resume rule

Resume only on `github.fix_requested` for #14917 (bot-fix label / maintainer
`@nv-slang-bot fix`). No polling task. A later fixer handoff should start from the triager's
updated memo (getDependencyKind shape, not the original getModuleDependencyFilePath).

## 12-09 20:30Z — draft PR open; review pending (triager [Report], Main-verified live)

Draft PR **[#14969](https://github.com/shader-slang/slang/pull/14969)** is open at head
**`41c7cbf1e7`** (Main-checked: open draft, `pr: non-breaking`, title "Add IModule::getDependencyKind
to classify module file dependencies"). It implements the maintainer-directed
`getDependencyKind(index)` enum — `slang::DependencyKind` {Unknown, OwnSource, IncludedFile,
ImportedModule} — with an ABI append-only slot and additive `fdkn` RIFF chunk for binary round-trip.
Tests green: new moduleDependencyKind unit test incl. binary round-trip, slang-unit-test 733/733,
front-end/serialization/module suites, formatting clean; critique gate all-approve. Issue 5-bullet
[7564567972](https://github.com/shader-slang/slang/issues/14917#issuecomment-7564567972) is current
(verified); no re-post. Peer review dispatched; CI run 48396054518 in flight. One open maintainer
question is flagged in the PR explanation (imports contributing their own `.slang` path entry; index
space unchanged here). Triager will forward [Triage Resolution] after the final [Fix Report].
**State: fixed pending review; webhook-driven.**

**21:34Z — review round 1 applied (fixer status; Main-verified head).** Round-1 REQUEST_CHANGES was
fully applied and acknowledged; PR #14969 advanced to **`9b6359e27b`** (Main-checked live). Round-2
review request is with slang-reviewer (sent 21:33Z). CI run 48410196212 waits at the human-priority
gate as expected for a bot PR. [Fix Report] follows the round-2 verdict.

**22:47Z — round-2 findings applied; final review pending (fixer status; Main-verified head).** PR
#14969 advanced to **`83d4b29bf4`** (Main-checked live). Applied: first-wins dedup rule documented +
pinned; `__include`, specialization-fold, TypeConformance and renameEntryPoint coverage; Specialized
lockstep assert; clarity nits. `IModule`-in-place was kept with stated justification. Codex
CODE_REVIEW + OUTPUT_REVIEW approve; the final (round-3) review request is with slang-reviewer; CI is
dispatched and waiting at the human-priority gate. [Fix Report] follows the final verdict.

**23:02–23:28Z — [Triage Resolution] forwarded, then a late-head artifact mismatch (Main-caught).**
The final review came back **APPROVE_WITH_NITS** and the fixer sent [Fix Report] at 23:02Z naming
head `83d4b29bf4`; triager forwarded [Triage Resolution] at 23:02Z with that head, cancelled the
backstop re-check (`i14917-recheck-7d94` session closed, verified), and refreshed issue comment
7564567972. **Main live check found a late bot-authored commit `808649c92`** at 23:24Z
("review: correct the recording-order docs and test the kind-byte clamp"): PR head is now
`808649c922…`, CI run 48422327315 on `83d4b29bf4` is cancelled/superseded, latest CI run
48430172769 on `808649c92` is waiting, and the explanation comment marker still names `83d4b29bf4`.
Main sent a targeted reconciliation to the fixer (msg 106553, delivered seq 26 at 23:28Z): report the
late commit, refresh PR explanation/status artifacts in place for the live head, and ensure the
reported state names `808649c92` + current CI. Chain is substantively fixed but **artifact refresh is
pending**; maintainers should review the live head and approve the current CI run.

**23:38Z — mismatch resolved (triager CORRECTION; Main-verified live).** The late commit was the
round-3 nit commit. Final state: draft PR #14969 at **`808649c922`** (Main-checked), 20 files,
+586/−40; explanation comment marker refreshed to `head=808649c922bb` (23:36:07Z) and issue 5-bullet
7564567972 PATCHed to the final head/CI (23:38:22Z); CI run 48430172769 on that head is `waiting` at
the human-priority gate. Review APPROVE_WITH_NITS at the final bot round; codex PLAN/CODE/OUTPUT all
approve at the final head; no unresolved bot findings. Human-reviewer items are unchanged
(IModule-in-place vs IModule2; the declined-with-justification nits). **State: closed bot-side —
held for human CI approval, review, undraft/merge.**

**12-10 00:14Z — verdict follow-through landed; artifacts re-reconciled (fixer report; Main-verified
live).** The 808649c922 commit was the round-3 nit application; after the verdict, the
follow-through items landed as **`a9dab3256b`** (clamp coupling note + composite first-wins
arbitration test; the dummy-entry-point branch is untestable because createDummyForPassThrough is
not exported from libslang-compiler, confirmed via `nm -D`). Main-checked live: PR #14969 head is
`a9dab3256b`, explanation comment marker `head=a9dab3256b03` (updated 00:03:10Z), issue status
comment 7564567972 refreshed to final head/8 commits/19 files +603/−17 (00:14:17Z), and CI run
48434504747 is `waiting` at the human-priority gate. Codex OUTPUT_REVIEW attested. **Current final
state:** draft PR #14969 @ `a9dab3256b`; human action = approve CI 48434504747, review, undraft/merge.
