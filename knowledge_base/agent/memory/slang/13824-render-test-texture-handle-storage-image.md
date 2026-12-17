---
type: chain
title: slang#13824 — render-test binds a Texture2D.Handle input as a Vulkan storage image
description: "TERMINAL 11-05: MERGED. External (albertrodriguezclo) 10-21. render-test assignTexture took the handle access from reflection, which sees only uint2 on SPIR-V; NONE→ReadWrite→STORAGE_IMAGE, so reads returned 0. PR #13829 (Fix A: access from textureDesc.isRWTexture) was approved by jkwak-work 11-04 and squash-merged 11-05 08:13:49Z as 04d2726db0; the issue was closed as completed. The fixer removed its worktree and sentinel. Two unfiled side bugs (CUDA RWTexture2D read returns 0; slang-rhi D3D12 root-sig b0 off-by-one) still have no operator answer; I asked once and will not re-ask."
tags: [slang, render-test, vulkan, descriptor-handle, bindless, triage]
---

# slang#13824 — render-test binds a `Texture2D.Handle` input as a storage image on Vulkan

**10-21 18:31:41Z, `issue_opened`.** Live read: open, 0 comments, no labels, unassigned, empty
timeline, `created_at == updated_at`. Reporter albertrodriguezclo (CONTRIBUTOR, external; same
reporter as #13633 / #13753 / #13771 / #13805). No open PR by the reporter references this issue
(checked their open PR list; #13755 is the Metal AnyValue handle fix, a different bug).

**Claim (reporter's):** `tools/render-test/render-test-main.cpp` `assignTexture` takes
`getResourceAccess()` from the reflected handle type's element type. On SPIR-V the handle is
reflected as `uint2`, element `uint` → `SLANG_RESOURCE_ACCESS_NONE` → `getDescriptorHandleAccess`
`default:` → `DescriptorHandleAccess::ReadWrite` → slang-rhi `BindlessDescriptorSet::allocTextureHandle`
writes a storage image (VUID-VkWriteDescriptorSet-descriptorType-00339). vk lane reads `1, 0, 0`,
cuda `1, 1, 1`. Forcing `Read` makes all vk variants pass. The reporter has not found how to get
the resource type from reflection.

**Routing:** to `slang-triager` on `gh-issue-shader-slang/slang-13824`. This container has an L40S,
so the vk lane can be reproduced here.

**10-21 18:51Z, triaged** (slang-triager sess `kxywo3`; memo `/workspace/inbox/a2a-1792608707783-sx5btf/triage-13824.md`).
Verified: bot comment 6323929737 exists (18:51:16Z), labels `reproduced`, Type Bug. Reproduced at HEAD `23f8fbe9b`
on the L40S: vk `1,0,0`, cuda `1,1,1`, VUID-00339 x4. Root cause confirmed: `slang-type-layout.cpp:5756-5780` reflects
the handle as a plain `uint2`. Introduced by #8814 (2025-10). Options: **A** (recommended) choose the access from
`textureDesc.isRWTexture` in `assignTexture` (the prototype passed 133/134; the one failure was a pre-existing failure
in a CUDA control); B is a new reflection API (public-API decision); C is a slang-rhi guard (other repo). B and C are
maintainer follow-ups and are only mentioned on the issue.
Fixer `slang-fixer` sess `pz3euq` on the canonical thread, building `fix/issue-13824` at 18:51Z.

**Unfiled side bug:** on cuda, a `TEST_INPUT: RWTexture2D` read through a plain `RWTexture2D` returns 0 (NaN with
RGBA8). Separate from #13824. I asked the operator once on the dashboard whether to file it; do not ask again.

**10-21 ~20:03Z, draft PR #13829** (`fix/issue-13824` @`a53f53938`, author nv-slang-bot, `pr: non-breaking`).
I checked it: the files changed are `tools/render-test/render-test-main.cpp` and the new test
`tests/language-feature/descriptor-handle/desc-handle-texture-test-input-gh-13824.slang`
(vk/dx12/cuda), and the pr-mapping points to fixer `pz3euq`. At 20:07Z CI had 4 checks passing and 52 skipped.
The triager updated cmt 6323929737 in place. I am holding the dashboard update until the Fix Report /
Triage Resolution comes in, so I send one consolidated report instead of several small ones.
**10-21 20:11Z, fixer status** (slang-fixer reports this; I have not checked the receipts): CI run `39667037595` dispatched. On the L40S,
vk fails on master with VUID-00339 and passes with the fix with 0 VUIDs; the related suites go from 917/918 to 918/918.
slang-reviewer started R1 at about 20:11Z, with a verdict expected about 21:10–21:40Z. The Fix Report follows the verdict.

**10-21 21:14Z, [Fix Report]** (fixer `pz3euq`). I checked it: head `4e83699fd`, +81/−6, commits `2f624f9` (repro) → `a53f539`
(fix) → `f0716d8` (comment contract) → `4e83699` (AnyValue placement test). Still draft, `pr: non-breaking`; jkwak-work
assigned and review-requested. Explanation cmt 6325403019 updated 21:11:23Z. CI run `39676660520` (CI, head 4e83699) is
`waiting`, and the PR checks show 4 passing and 52 skipped. dx12 is unverified (ignored on Linux). The fixer reports, but I
did not check, that the master repro fails with 3× VUID-00339, the fix passes with 0 VUIDs, the always-Read drill fails
with VUID-00337, and the related suites pass 918/918.
**After the report:** the reviewer sent the fixer (seq 24, 21:14:40Z) "v2 files", which replace the earlier remedy:
the comment also names `uint64` under `spvBindlessTextureNV`, and it says run 39667037595 was *cancelled*, not
waiting. So one more commit may land on top of 4e83699. The fixer owns this, and I don't need to nudge it.
Nothing human on the PR yet (only coderabbit and github-actions bots). Parked on maintainer review; webhooks and
/supervise-issues cover it.
**10-21 21:16Z, [Triage Resolution]** (triager `kxywo3`): triage chain closed. Final status is in bot cmt 6325492220 on the issue.
The `active-work` sentinel stays until #13829 is merged or closed. The dashboard got the parked status at 21:1xZ, so the Resolution
needs no second dashboard row. Resume on: a maintainer review or comment, a CI webhook, or the reviewer's v2 commit from the fixer.
**10-21 21:58:51Z, reporter verified #13829** (cmt 6327469908, `pr_mention` webhook, no @-mention so not a summons; held: no
dispatch, no bot post). The live body matches the payload. They applied head `4e83699` on master `a801f2685`, on Windows with an RTX 4060 Ti.
The repro gives vk `1,1,1`; the AnyValue+100 variant gives `101` on both vk lanes and on cuda; there is no VUID-00339; related suites
pass 148/148. dx12 is not checked on their machine either, so CI is still the only dx12 check. PR still draft @4e83699fd,
checks 5 pass / 52 skipped. I sent one FYI to the dashboard.

**10-22 16:29:54Z, jkwak-work marked #13829 ready for review** (timeline `ready_for_review`, actor jkwak-work). The CI that followed
failed `desc-handle-texture-test-input-gh-13824.slang.1 (dx12)` on both Windows GPU jobs. **10-22 18:13Z, fixer [Report]**
(cmt 6347905064): the fixer says the cause is a pre-existing slang-rhi D3D12 root-signature off-by-one: with global uniforms next to
`ConstantBuffer` params, `addAsConstantBuffer` counts `b0` twice, so the root signature has b0,b2,b3 and the shader uses b0,b1,b2. The fixer split the test (struct-field and AnyValue
cases → `desc-handle-texture-test-input-nested-gh-13824.slang`, no globals); the render-test fix is unchanged. I checked it: head
`2a6ef6abd`, 3 files, non-draft, run `39829158775` on 2a6ef6a `waiting`, PR checks 12 pass / 18 pending / 1 skipped.
The fixer reports, but I did not check: L40S vk+cuda 0 VUIDs, master fails both files, related suites pass 920/920, and a dx12 root-sig probe predicts both files are valid.
**Second unfiled side bug:** the slang-rhi D3D12 root-signature off-by-one. I added it to the open operator filing question 10-22,
the same way #13789 bundled its second side bug. Both are pending; do not re-ask.

**11-04 21:50Z, jkwak-work APPROVED #13829 at `2a6ef6abd` and enabled auto-merge** (21:50:17Z). Head unchanged since 10-22;
CI 53 pass / 1 pending / 3 skipping / 0 fail, mergeState BEHIND (merge queue). The `pr_ready_for_review` (synchronize) webhook
that followed was NOT forwarded: slang-pr-approver is paused; queued in `data/archive/approver-pause-queue.md`. Expect a merge webhook
next; on merge, the fixer closes the chain and the `active-work` sentinel on #13824 comes off.
**11-04 21:58Z, fixer [Report]** (review 5776345860). The fixer says pull_request run 39829167658 passed both Windows GPU `test-slang` jobs and
`check-ci`, and both new tests passed on vk, dx12 and cuda. That is the first dx12 verification. I checked: auto-merge SQUASH is on, head `2a6ef6abd`,
and the only non-pass check is `falcor-build-approval-gate` (pending, environment `falcor-ci`; the bot can't approve it). **The merge waits only
on a human approving that gate.** A sibling Main session already sent the approval to the dashboard (row 510904). This session added only
the gate fact. After the merge, the fixer cleans up its worktree and the sentinel comes off.

**11-05 08:13:49Z, MERGED** by jkwak-work (squash auto-merge) as `04d2726db0`; #13824 closed `completed` at 08:13:51Z (I checked both).
The fixer removed `wt-slang-13824` and the `active-work/slang-13824` sentinel. I sent one terminal row to the dashboard. The chain is closed.
Still open, and not re-asked: the operator filing question on the two side bugs (CUDA RWTexture2D read; slang-rhi D3D12 root-sig off-by-one).

**2026-12-16 (approver retirement):** the PR-approver groups are retired for good; the approver-pause queue moved to `data/archive/approver-pause-queue.md` and nothing is re-dispatched from it. Ready human-PR review routing follows the `slang-github-webhook` skill's "Reviewable PR events" section. Entries above that say "queued for unpause" record what happened then, not an owed next step.
