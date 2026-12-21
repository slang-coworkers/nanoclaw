---
type: chain
title: "slang-rhi#1047 — per-queue submission IDs as core completion model; IFence optional native-only"
description: Design proposal triage (skallweitNV, MEMBER) — direction sound, all 5 open questions answered with code evidence; PARKED for maintainer design decision, re-check 2027-01-01
tags: [slang-rhi, fence, submission-id, icommandqueue, design-proposal, parked]
---

# slang-rhi#1047 — per-queue submission IDs; IFence optional

**Origin.** `issue_opened` webhook 12-18 10:38Z, author skallweitNV (MEMBER). Design proposal:
surface per-queue monotonic submission IDs on `ICommandQueue` (`submit` out-id,
`getCompletedSubmissionId`, `waitForSubmission`), demote `IFence` to optional native-only
Feature atoms (Fence/SharedFence), staged migration incl. slangpy. Cites the fence-emulation
bug treadmill: open PRs #998 (CUDA, 571+), #1042 (wgpu, 41+), #1044 (wgpu, 234+), #1046
(d3d12/metal wait-any, 339+) — ~1185 lines of pending fixes for the emulated path.

**Triage (slang-triager, 12-18; analysis cmt 7838048538 on the issue, verified posted):**
feature-request / medium / P2 (gates fate of the 4 fence PRs) / core API + all backends /
no duplicate. Verified against main `d29c45d`: `m_lastSubmittedID`/`m_lastFinishedID` exist on
d3d12/vk/metal/cuda (slang-rhi.h:3154-3206 ICommandQueue, new virtuals must APPEND after
`getTimestampCalibration` :3205); **correction** — wgpu has NO completion tracking at main yet
(arrives with PR #1044); cpu/d3d11 counters only. slangpy already synthesizes exactly the
proposed model on a global fence (sgl device.cpp:1195-1217/1270-1276; count=1 `waitForFences`;
host-signals only for CUDA interop). Recommends Approach A (staged adopt: IDs additive →
Feature gating → slangpy migration, ~600-800 lines, 4-step PR stack); answers: Q1 conservative
min-across-streams; Q2 per-queue enough; Q3 keep Fence+SharedFence atoms; Q4 **drop wait-any**
(no in-tree consumer; deletes most of #1046); Q5 defaulted out-param. Sequencing: land #998+#1044
regardless; decide Q4 before #1046; #1042 low-cost either way. Feature X-macro has no fence atom
today (gating is per-backend createFence override). No ABI guarantee since rhi#895 but append
vtable rules still apply.

**State:** PARKED awaiting maintainer design decision (skallweitNV + maintainers own the 5
open questions + PR sequencing). No fixer handoff — no fix request. Type=Feature set on the
issue. One-shot re-check task `rhi1047-recheck-2f6d` on the triager group (fires ~2027-01-01,
14d out — verified in ncl tasks). Triage memo:
`/workspace/inbox/a2a-1797590719432-kdsru1/triage-slang-rhi-1047.md` (copy into this folder if
the inbox is cleaned before the re-check lands).

**Update 12-18 (mention comment cmt 7838362500):** skallweitNV posted a detailed follow-up (his own
code-reading; not built/run): direction holds; six spec fixes for step 1 (one ID per submit incl.
empty; IDs non-dense with 0 always-complete; commit ID only after driver accepts submit — Vulkan
rule; CUDA cross-stream **not** conservative today — possible live bug in `updateFence`
premature-retirement, kept by #998, suggested fix = record event on previous stream; narrower
thread-safety wording, new methods must not call `retireCommandBuffers`; error behaviour for device
removal/failed cmd buffers/stream capture; allow lazy markers). slangpy: direct submission-ID
calls, keeps 2 interop-only shared fences via `cuImportExternalSemaphore`, must migrate before
CUDA fence warnings. Open questions converge with the triager's answers (Q1 conservative but only
after point-3 fix; Q2 per-queue; Q3 keep both atoms; Q4 drop wait-any; Q5 defaulted out-param).
Sequencing: land spec fixes with step 1; keep #998's event pool + trackSubmission, drop its fence
layer; skip #1042; decide wait-any before #1046; slangpy single migration PR. Forwarded to
slang-triager on the canonical thread (msg 23) — its call on a bot reply, with instruction to
verify the point-3 CUDA claim itself before agreeing publicly.

**Follow-up handled (triager, 12-18 11:02, reply cmt 7838436999 — verified posted):** all six
spec fixes verified at main `d29c45d` (code-shape only, caveat mirrored). Point-3 CUDA
cross-stream premature-retirement hazard CONFIRMED from code shape (lazy default-stream submits
no event cuda-command.cpp:1368-1372; updateFence maxes :1261-1262; retire gate :1112-1116 frees
eventless CBs while executing; #998 keeps it verbatim, single-stream test only). Triager added
three deltas in the reply for the first PR: Metal same unlocked `m_commandBuffersInFlight`
(metal-command.cpp:1266-1284); D3D12 shared `m_globalWaitHandle` also in query-readback paths
(d3d12-query.cpp:131-136/:270-275); CUDA capture skips in-flight tracking (:1346-1352) — spec
must decide captured-submit CB lifetime. Offered to file the point-3 hazard as its own issue if
he wants it tracked. CANNOT-DETERMINE: Metal failed-CB signal behavior (no Mac) — completion
handlers are the safer spec choice. Chain stays with the design owner; re-check
`rhi1047-recheck-2f6d` stands 2027-01-01.

**Contributor input 12-18 (cmt 7888045803):** albertrodriguezclo (CONTRIBUTOR, author of open PRs
#1044/#1046) adds WebGPU spec inputs (per-submit futures must be drained or Dawn keeps tracking;
`getCompletedSubmissionId` needs `WaitAny` timeout-0 or polling never ends; WASM path unchecked;
device-loss → error-status resolution semantics needed for `waitForSubmission`; D3D12
one-event-per-call from the start — his #1046 two-thread test showed a stolen wake-up; Metal
finite-timeout wait needs the block to keep the semaphore alive; can M4-check failed-CB signal),
volunteers to implement the WebGPU backend for step 2 + semantics-pinning tests (never-early,
in-order, empty-submits, failed-submit, multi-thread waits, terminating poll) runnable on
D3D12/Vulkan/Dawn/Metal, and asks the design owner whether #1044/#1046 should land as interim
fixes (offers to cut the wait-any parts from #1046). Forwarded to slang-triager (msg 29) —
triager's call on a brief bot reply; interim-PR sequencing stays with skallweitNV; no fixer
handoff (human implementing himself).

**Contributor round handled (triager, 12-20, reply cmt 7888084378 — verified posted):** all his
claims verified against the actual #1044/#1046 diffs (per-submit future draining + bounded-pending
test; device-loss advance+error; WaitAny timeout-0 exists in #1044's updateLocked though
getCompletedSubmissionId is design-note only; #1046 stolen-wake-up test + per-call-event rewrite;
Metal SemaphoreRef block-held retain). Bot reply added: per-call-event fix should sweep the
query-readback paths sharing `m_globalWaitHandle`; his test list is missing the CUDA multi-stream
never-early/in-order case (the confirmed point-3 hazard, no CUDA runner); WASM zero-timeout-poll
caveat endorsed. Interim-PR question explicitly left to skallweitNV — not answered by the bot.
His M4 check would close the Metal failed-CB CANNOT-DETERMINE item. Re-check stands 2027-01-01.

**Routing notes.** A maintainer `@nv-slang-bot fix` or `bot-fix` label on this issue → forward
to the triager session on canonical thread `gh-issue-shader-slang/slang-rhi-1047` (or the
fixer session if one exists by then). The 4 fence PRs are human/maintainer PRs — mentions on
them route per the webhook skill, not through this chain.
