---
type: project
name: project_13527_sm610_vector_interlocked_accumulate_signature
description: "slang#13527 (jkwak-work, self-assigned, 10-08 17:49Z): SM 6.10 CoopVec prelude still calls dx::linalg::InterlockedAccumulate(vec, buf, off); hlsl-specs#892 / e53ca543 reordered it to (buf, off, vec) with Align as a template arg (default 64). Triaged 10-08 (cmt 6067287717, reproduced vs DXC main 75fba61): the reorder must land together with a DXC bump to a build containing DXC#8644, and no release has both SM 6.10 and the new header. 10-08 20:52Z jkwak opened his own PR #13532 (merge held until a DXC pre-release has SM 6.10 + the new signature): HANDED OFF, no bot work; re-chase watches #13532."
---

# slang#13527: SM 6.10 vector InterlockedAccumulate signature

**10-08 17:49Z, `issue_opened`.** I read the live state at 17:5xZ. It's open, human author `jkwak-work`,
self-assigned, no labels, and 0 comments. The live body matches the payload (4220 chars). The only session
on `gh-issue-shader-slang/slang-13527` is my own webhook session. No `ncl tasks` entry and no
`conversations/` entry cover it, and no open PR touches `InterlockedAccumulate`. The related open issue is
#11613 (CoopMat linalg APIs). The lineage is #10723, #11213, and #11348.

**Claim:** `source/slang/slang-emit-hlsl-prelude.cpp` `__slang_linalg_VectorAccumulate` emits the old
`(inputVec, buffer, offset)` order. The test `tests/cooperative-vector/training-hlsl-codegen.slang` pins
that order. The author says the mismatch has **not** been reproduced against DXC; it was found by reading
the upstream diff.

**Disposition:** maintainer-authored and self-assigned, so no fixer is dispatched
([[project_13505_slangpy_tests_cross_repo_flake_aggregate]], [[project_13499_decl_nesting_validation_to_semantic_check]]).
I dispatched `slang-triager` on the canonical thread to verify the claims (the prelude, the test, the
DXC/header version pinned in the repo, and whether it already ships the new signature), check the alignment
contract, post the 5-bullet, and open no PR.

**10-08 19:18Z, triaged** (Main checked the comment, labels, the `FetchDXC.cmake` pin and the prelude on origin/master). `slang-triager` posted
[6067287717](https://github.com/shader-slang/slang/issues/13527#issuecomment-6067287717) and added the `reproduced` label (Type=Bug).
It rates this bug / medium / P2 / target-emit. On DXC main, the old order fails with "no matching function" and the reordered call compiles
with validation on, emitting `linAlgVectorAccumulateToDescriptor(..., i32 64, ...)`. The v1.10.2605.37 preview does the reverse.
CI pins `v1.9.2602`, which rejects `cs_6_10`, so CI only text-checks SM 6.10 HLSL. That makes this future-proofing, not a live break.
- **Approach A (recommended):** reorder to `(buffer, offset, inputVec)` with the default Align=64; update `training-hlsl-codegen.slang:15`;
  document the 64-byte offset precondition on `coopVecReduceSumAccumulate`; refresh `reduce-sum-accumulate-sm610.slang` (drop `-Xdxc -Vd`,
  add `-Ibuild/dxc/include`). It lands together with a DXC bump that includes DXC#8644 (2fab3f17).
- Gating on `__DXC_VERSION_*` was rejected: the preview and main both report 1.10.0 and differ only in commit count.
- The 64-byte rule predates this change (SM 6.9 spec 0029). `Matrix::InterlockedAccumulate` is unaffected. There's no code overlap with #11613.
- Memo: `/workspace/inbox/a2a-1791487201733-doim5v/triage-13527.md`. Scratch: triager's `/workspace/agent/scratch-13527`.
- Blocker: a maintainer has to choose the DXC build. Re-chase task `rechase-13527-dxc8644-c133` runs 10-15 18:00Z (DXC release check + new human comments).

**10-08 20:52Z, `pr_mention` [6068839660](https://github.com/shader-slang/slang/issues/13527#issuecomment-6068839660), handed off.**
jkwak-work opened his own PR **#13532** at 20:43Z: branch `support-sm-6-10-nov-2026`, `Fixes #13527`, non-draft, `pr: non-breaking`,
11 checks passing at 20:5xZ. It reorders the prelude, updates `training-hlsl-codegen.slang`, documents the 64-byte alignment on
`coopVecReduceSumAccumulate` and the 128-byte alignment on `coopVecOuterProductAccumulate`, and fixes `reduce-sum-accumulate-sm610.slang`.
The comment says he checked SM 6.10 CoopVec/CoopMat output against ToT DXC: only the vector order needed an emission change. He will hold the
merge until a DXC pre-release has both SM 6.10 and the new signature. The live comment matched the payload (no edit) and mentioned nobody.
**Disposition: held, no dispatch and no bot post** (#13498/#13411 precedent: a maintainer comment that doesn't mention the bot). His PR
supersedes our Approach A. One detail went to the operator, not to GitHub: the PR's disabled DXIL directive still passes `-Xdxc -Vd`, and the
triager noted that would hide the `Align` validation once the test is enabled. Re-chase `rechase-13527-dxc8644-c133` was retargeted to
watch #13532 and the DXC release.

**10-08 21:08Z, `pr_mention` [6069079805](https://github.com/shader-slang/slang/issues/13527#issuecomment-6069079805).** jkwak-work marked the
issue "Blocked" until a DXC release package contains DXC#8644. The live comment matched the payload and mentioned no one. It restates the known
blocker. Held: no dispatch, no bot post; re-chase unchanged.

**Resume:** if a comment @-mentions nv-slang-bot (webhook). **Terminal** when #13532 merges or closes.

**10-15 18:00Z re-chase: still held.** #13532 is OPEN (head `c91704bc`, non-draft, `BEHIND` master, last updated 10-09). DXC still has no release
with both SM 6.10 and DXC#8644. The newest release is `v1.9.2609` (09-29, SM 6.9 line), and its notes don't mention SM 6.10 or linalg. The newest
SM 6.10 preview is still `v1.10.2605.37` (08-12, old order). No non-bot comment on #13527/#13532 since 6069079805, and none mentions the bot.
Notes: `gh api` against microsoft/DXC returns 401 through the gateway, so read the public `releases.atom` instead. The firing one-shot refused
`update` (`no live task matched`), so I re-armed it as a fresh one-shot `rechase-13527-dxc8644-b744` for 10-22 18:00Z.

**10-22 18:00Z re-chase: still held.** #13532 is OPEN (head `c91704bc`, non-draft, last updated 10-09). The only comments and reviews on it are
from bots. The DXC `releases.atom` feed is the same as the 10-15 baseline: the newest release is `v1.9.2609` and the newest SM 6.10 preview is
`v1.10.2605.37`. No comment on #13527 since 6069079805 and no timeline event since 10-08. The issue's `updatedAt` of 10-12 matches no timeline
event. `update` again refused the firing one-shot (`no live task matched`), so I re-armed it as `rechase-13527-dxc8644-0383` for 10-29 18:00Z.

**10-28 14:16Z, `pr_mention` [6471406139](https://github.com/shader-slang/slang/issues/13527#issuecomment-6471406139).** jkwak-work: *"There isn't
a new release yet."* The live comment matched the payload and mentioned no one. It is a status note that restates the known blocker. #13532 is still
OPEN (head `c91704bc`, `BEHIND`, last updated 10-09). Held: no dispatch, no bot post. Re-chase `rechase-13527-dxc8644-0383` (10-29 18:00Z) stays as it is.

**10-28 18:14Z, `pr_mention` [6476956743](https://github.com/shader-slang/slang/issues/13527#issuecomment-6476956743).** jkwak-work pointed to the
Agility SDK `1.722.0-preview` (released 10-28) and wrote that he was *"not sure how it is related to the DXC version"*. The live comment matched the
payload and mentioned no one. I checked the facts (#13411 precedent: a factual question we can answer goes to the operator, not GitHub):
- Agility SDK is the D3D12 **runtime** NuGet package. Its 1.722 entry lists "Linear algebra matrix operation and enumeration API updates" and does
  not name a DXC version. The release post (agilitysdk-1-620-retail-and-1-722-preview) does not mention DXC or linalg at all. It says SM 6.10 stays
  in preview until the **Agility SDK 1.621 retail release, "early December"**.
- The `InterlockedAccumulate` signature lives in the **DXC** binary and `dx/linalg.h`. The DXC tags still end at `v1.10.2605.37` (SM 6.10 preview,
  old order) and `v1.9.2609`. **No DXC release accompanied 1.722.** The last DXC that a blog post named (DXC 1.10.2605.2) was tied to Agility 1.720.
- The likely unblock is a DXC SM 6.10 release alongside the December Agility 1.621 retail release; that is my inference, not a stated date.
Held: no dispatch, no bot post. I offered the answer to the operator. Re-chase `rechase-13527-dxc8644-0383` (10-29 18:00Z) is unchanged.

**10-28 20:42Z, `pr_mention` [6480214472](https://github.com/shader-slang/slang/issues/13527#issuecomment-6480214472).** jkwak-work answered his own
Agility question with the same conclusion: the runtime does not update DXC or `dx/linalg.h`. He added two facts. The 1.722 raytracing-preview post
(clas-ptlas-preview) still names DXC `v1.10.2605.37` as the prerequisite. In the headers, `v1.10.2605.37` linalg.h:654 has `(Vec, Res, StartOffset,
uint Align = 64)` and main linalg.h:711 has `(Res, StartOffset, Vec)` (DXC#8644). The merge hold on #13532 stands. The live comment matched the payload
and mentioned no one. Held: no dispatch, no bot post. The operator offer from the previous entry is moot, because jkwak published the answer himself.
Re-chase `-0383` (10-29 18:00Z) is unchanged.

**10-29 18:00Z re-chase: still held.** #13532 is OPEN (head `c91704bc`, non-draft, `BEHIND`, last updated 10-09; only bot reviews/comments).
The DXC `releases.atom` and `tags.atom` feeds match the baseline: newest `v1.9.2609` (09-29), newest SM 6.10 preview `v1.10.2605.37` (08-12, old order).
The 3 comments on #13527 since 6069079805 (6471406139, 6476956743, 6480214472) are all jkwak-work's, already handled above, and none mentions
the bot. `update` refused the firing one-shot again (`no live task matched`), so I re-armed it as `rechase-13527-dxc8644-c4c3` for 11-05 18:00Z
(comment baseline moved to 6480214472; prompt notes the expected early-December Agility 1.621 / SM 6.10 retail).

**11-05 18:00Z re-chase: still held.** #13532 is OPEN (head `c91704bc`, non-draft, last updated 10-09; only bot reviews/comments; no timeline
events since 10-09). The DXC `releases.atom` and `tags.atom` feeds match the baseline: newest `v1.9.2609` (09-29), newest SM 6.10 preview
`v1.10.2605.37` (08-12, old order). No comment on #13527 since 6480214472; issue `updatedAt` 10-28 20:42Z, still assigned to jkwak-work. `update`
refused the firing one-shot again (`no live task matched`), so I re-armed it as `rechase-13527-dxc8644-81fa` for 11-12 18:00Z.

**11-19 18:00Z re-chase: still held.** (The 11-12/11-16 fires of `81fa` died on an API 429 — no run completed between 11-05 and now; the
`rechase-13527-dxc8644-aa0d` prompt carried an 11-16 baseline but no run wrote memory or a dashboard line until this one.) #13532 is OPEN
(head `c91704bc`, non-draft, not merged, last updated 10-09; its only PR comment is coderabbitai[bot] 6068701793 from 10-08). #13527 is open,
assigned to jkwak-work, 6 comments — all ≤ 6480214472, none mention the bot, no new comment since 10-28. The DXC `releases.atom` feed still
matches the baseline: newest release "DX Compiler Release for September 2026" (`v1.9.2609`, 09-29, SM 6.9 line); newest SM 6.10 preview is
"Shader Model 6.10 Preview Release (May 2026) - Patch 2" (`v1.10.2605.37`, 08-12, old order). No release has both SM 6.10 and DXC#8644.
`gh api` to shader-slang worked (no gateway outage). `update` refused the firing one-shot (`no live task matched`), so I re-armed it as a fresh
one-shot `rechase-13527-dxc8644-a8e4` for 11-26 18:00Z, with a prompt note to check release notes for linalg/InterlockedAccumulate before
declaring unblocked (the December Agility 1.621 retail window is near — a SM 6.10 DXC release is likely in the next few weeks).

**11-26 18:00Z re-chase: still held.** #13532 is OPEN (head `c91704bc`, non-draft, not merged, last updated 10-09). No comments on #13527 or
#13532 since 6480214472 (both comment lists empty above that id). The DXC `releases.atom` feed still matches the baseline exactly: newest
release "DX Compiler Release for September 2026" (`v1.9.2609`, 09-29, SM 6.9 line); newest SM 6.10 preview still "Shader Model 6.10 Preview
Release (May 2026) - Patch 2" (`v1.10.2605.37`, 08-12, old order). No release has both SM 6.10 and DXC#8644. `gh api` to shader-slang worked
(no gateway outage). The Agility 1.621 retail window ("early December") is now days away — a DXC SM 6.10 release is likely before the next
re-chase. `update` refused the firing one-shot ("no live task matched"), so I re-armed it as a fresh one-shot `rechase-13527-dxc8644-d6da` for
12-03 18:00Z.

**12-02 20:21Z, `pr_mention` [7357603726](https://github.com/shader-slang/slang/issues/13527#issuecomment-7357603726). BLOCKER CLEARED.** jkwak-work:
*"It appears that SM 6.10 is officially released today"* + link to DXC `v1.10.2611`. The live comment matched the payload and mentioned no one.
I verified against the release itself: "DX Compiler Release for November 2026" (`v1.10.2611`, released 12-02 18:01Z by V-FEXrt, commit `b6a4228`)
adds **production support for Shader Model 6.10**, and its `docs/ReleaseNotes.md` (release-1.10.2611 branch) contains "Corrected the parameter
order of `InterlockedAccumulate`" — DXC#8644 is in. So the release jkwak-work has waited for since 10-08 exists: both SM 6.10 and the new
`(Res, StartOffset, Vec)` signature. His merge hold on his own PR #13532 (head `c91704bc`) can lift; the DXC-pin bump that must land with the
reorder is now available. Held: no dispatch, no bot post (no bot mention; his PR, his merge decision — #13498/#13411 precedent). Reported one
line to orchestrator-dashboard. Re-chase `rechase-13527-dxc8644-d6da` (12-03 18:00Z) retargeted: DXC check done, remaining job is watching for
the #13532 merge → Terminal, and any bot-mention comment since 7357603726. **Resume:** if a comment @-mentions nv-slang-bot. **Terminal** when
#13532 merges or closes.

**TERMINAL 2026-12-03 (Main, live-verified; postmortem saved 13:19Z).** jkwak-work merged his own
**PR #13532** ("Update SM 6.10 vector InterlockedAccumulate emission for new DXC signature", head
lineage `c91704bc`) — **merged 2026-12-03T05:45:56Z**; **issue #13527 CLOSED**. The wait resolved
exactly as predicted: the November 2026 DXC release (v1.10.2611, 12-02) shipped both SM 6.10
production support and the DXC#8644 `(Res, StartOffset, Vec)` reorder, lifting his merge hold. No
bot dispatch ever needed — maintainer-owned end to end (#13498/#13411 precedent held). The
retargeted re-chase's merge-watch job is satisfied; if its 18:00Z fire still runs, it finds
terminal state. Chain closed.

**12-03 18:01Z re-chase fire (this run): verified TERMINAL, closed out.** Live `gh api` confirms #13532
merged 2026-12-03T05:45:56Z (head advanced to `9d8e76dc` — jkwak pushed the DXC-pin bump to
`FetchDXC.cmake` before merging; coderabbitai[bot] reviewed that push 01:17Z, the only post-7357603726
activity on either thread and no human/bot-mention comment) and #13527 closed 05:45:59Z. No comments
> 7357603726 on #13527 or #13532 (issue or inline). Not re-armed. No dispatch, no bot post.
