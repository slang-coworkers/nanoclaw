---
type: project
title: "slang#8774 / PR #13897 — WGSL workgroup-uniform builtins via explicit-context pass"
description: Fixer chain reworking oversized PR #13897 into a stacked PR series per maintainer feedback (jkwak-work, 2026-12-15).
---

# slang#8774 / PR #13897

**Issue #8774** (open, label WebGPU): "WGSL backend emits module-scope `var<private>` for builtins breaking uniformity analysis for subgroup ops".

**PR #13897** — `fix/issue-8774-uniform-ctx`, "WGSL: pass workgroup-uniform built-in inputs to callees through the explicit-context pass". Opened ~2026-10-23, branch base `135570a7` (stale); head pushed 2026-12-15T19:24Z. Non-draft, ~757 adds / 68 dels / 10 files (~410 non-test lines — over the 200-line review block). Shepherd assignee jkwak-work.

## 2026-12-15 — maintainer rework request

jkwak-work (comment 7747087602): "This PR is too big and I am having a hard time understanding it." (after earlier "looks very promising").

Fixer same-turn reply (comment 7747355502): split into a stack of small PRs —
1. **Foundation** (no WGSL behavior change),
2. Behavior + #8774 tests.

**Fixer next-actions (in progress):** plan review critique → re-branch existing commits onto current master (expect path-move conflicts from #14514) → build + verify each step → open stacked drafts → ask a maintainer to close #13897 in favor of the series. Closing #13897 is fixer-operator-gated; plan is a maintainer closes it from GitHub once the series is up.

**12-15 19:49Z:** three stacked branches assembled on current master (179/197/102 non-test lines; combined delta = #13897's exact 351+/59−; conflicts were include-path + test-directive-style adaptations only). Build + test of all three steps in progress, ETA ~40 min.

**12-15 21:33Z — rework complete, series up:** stacked drafts open, all verified live: **#15219** (`fix/issue-8774-context-1`, foundation 181 lines, no behavior change) → **#15220** (`...-context-2`, behavior + six tests, 198 lines, Fixes #8774) → **#15221** (`...-context-3`, comments-only, 89 lines). All `pr: non-breaking`, CI triggered, explanation comments posted; series link on #13897 (cmt 7750128211) asking a maintainer to close it in favor of the series. Verification: Debug builds ×3, six test files pass with SLANG_RUN_SPIRV_VALIDATION=1 (vk GPU rows on L40S; FileCheck/Tint rows → CI). All critique stages approved (PLAN/CODE/OUTPUT_REVIEW). **Peer review dispatched to slang-reviewer (~20-30 min); on verdict → review rounds.** #13897 stays open until a maintainer closes it.

## Infra side-note (12-15)

`nvidia-smi` fails in the slang-fixer container and reproduced in Main's: "Failed to initialize NVML: Unknown Error" — while Vulkan compute still executes and passes (fixer's vk GPU test rows green today). Container env headers still claim L40S + CUDA driver init OK at spawn. Reported to operator on orchestrator-dashboard 12-15 (~21:40Z). Do not re-post unless new facts.

## 12-16 — review round 1 verdict + relay quirk

Reviewer delivered the r1 combined review as TWO sends: a verdict **summary** to the fixer owner session (u2gc1a seq 112, 00:40Z) and the **full report file** to Main's session by mistake (my msg 104). All three steps **REQUEST_CHANGES, 0 🔴 bugs** (gaps + clarity only; heads 15219@4e549898 · 15220@7c5217bb · 15221@bac7a393). Common root candidate: the `isWGSLWorkgroupUniformSystemValue` docstring inaccuracy (`WorkgroupCount`/`WaveCount` omitted) recurs in all three steps. Fixer flagged the missing file (seq 119); Main relayed it pinned (u2gc1a seq 114, verified) — cross-group pin + thread_id + in_reply_to=<fixer's report row> per the routing memory. Fixer proceeding with rounds.

**Routing notes:**
- No reply/ack needed from Main on the 12-15 report (no blocker, no question — content-free ack forbidden).
- The re-branch is new stacked branches, NOT a force-push of the reviewed #13897 head — consistent with the "merge, not rebase" rule for reviewed PRs (#13897 stays untouched until closed).
- When stacked PRs open, they need `report_pr_created` each (pr_session_mappings) and their own memory entries.

## 12-16 — round 1 applied, round 2 dispatched

02:29Z report (heads verified live: 15219@93a45403e3 · 15220@5d95c55d80 · 15221@cf1c2461b6eb): r1 findings applied in full (predicate extended to SV_WorkgroupCount/SV_WaveCount, groupshared assert, comment fixes, new multi-entry whole-program test, -validate-ir rows ×5, pinned input-derived names); helper rename + one doc clause declined with 199/200-line-ceiling justification, recorded as follow-ups. Stack re-merged onto master twice overnight (master moves #15214/#15218/#15144/#15117/#15104 — none touch stack files). Sizes 199/199/111. Verification green (7 test files, vk GPU rows, filecheck hand-verified). Round-2 request dispatched to slang-reviewer (msg 121); CI re-triggered 02:01Z but queue is hours deep.

**Infra (reported to operator 12-16):** (a) host explanation-comment gate malfunction — refuses [Fix Review Request] markers claiming stale heads (4e54989/7c5217bb) while live comments provably carry the new heads; fixer worked around via the gate's plain-message fallback. (b) NVML/nvidia-smi still failing (repeat of 12-15 note, Vulkan fine).

## 12-16 — round-2 requests landed, final review in flight

03:20Z report (heads verified live: 15219@93a45403e unchanged · 15220@bc7568594 · 15221@f2943a825): reviewer's two round-2 requests complete — (1) widened classifier pinned by tests/wgsl/uniform-builtin-context-extended.slang in step 2 (WaveGetNumWaves + WorkgroupCount through [noinline] callees, per-entry compiles for the by-value shape; both-builtins modules take struct form — plan review caught it), (2) four-value coverage stated in step 3 doc. Mis-amended tip re-split into two clean commits. Sizes 199/199/111; verification green (8 test files, vk GPU rows). Follow-up request dispatched (msg 125) naming moved heads; full-stack round-2 review in flight (requests 121 + 125). CI: light checks pass, full matrix draft-gated. Awaiting round-2 verdict → APPROVE → [Fix Report], or closing REQUEST_CHANGES → apply + re-request. No blocker.

## 12-16 — round-2 verdicts handled, round 3 in flight

07:19Z report (heads verified live: 15219@ba6ec6f79 · 15220@9ced7f3a4 · 15221@af4b33497): r2 = steps 1/2 APPROVE_WITH_NITS, step 3 REQUEST_CHANGES (4 comment-precision gaps; reviewer verified all r1 findings CLOSED). All applied: step-1 groupshared precondition moved from assert into the by-value gate (fail-safe struct fallback — reviewer's suggestion), step-3 gaps fixed with suggested wordings, nits in one comment-lines-only commit. Two WGSL-specific renames declined with per-helper size/charter justification. Master advanced 3× mid-round (#14997 touches slang-emit.cpp, no hunk overlap) — stack rebased each time. Sizes 199/199/152. Round-3 request dispatched (msg 129). Gate defect recurred at round-3 marker (cache now 3 generations stale) — already escalated to operator 02:45Z (msg 137), no re-post per dedupe rule; fixer informed. Awaiting round-3 verdict.

## 12-16 — TERMINAL (bot-side): series APPROVE, awaiting human review

07:49Z [Fix Report] (marker stripped by the known gate defect): round-3 verdict **APPROVE on all three steps** — 0 bugs, 0 gaps open, every r1 (12) and r2 (4 + carryover + question) finding verified closed at head by the reviewer; delta audit clean, "nothing unclaimed". Final heads: #15219@ba6ec6f79 (199) → #15220@9ced7f3a4 (199, Fixes #8774) → #15221@af4b33497 (152), stack on current master 6f7b313f, rebased through every master advance. Review-driven hardening: classifier covers all four WGSL-uniform built-ins, by-value groupshared precondition enforced in the gate with fail-safe struct fallback. Two renames + five kept-candidates declined with justification, posted as follow-up candidates on #13897 (cmt 7763034882, verified live). Tests: 8 WGSL files green with SLANG_RUN_SPIRV_VALIDATION=1 (vk on L40S); branches build Debug.

**State:** human review pending (jkwak-work shepherds #15220/#15221, jhelferty-nv #15219); then a maintainer closes #13897 in favor of the merged series (fixer is operator-gated from closing it itself). Ready-flip pending — goes on the weekly list once CI is green (full matrix is draft-gated; bot-priority retry queue reruns when the queue quiets — verify CI green before listing). Fixer keeps worktree + sentinel until the PRs' fate arrives via webhook. Webhook events route to the fixer owner session (pr-mappings). No Main action outstanding.

## 12-17 — DIRECTION CHANGE: maintainer asks for disable-pragma PR

20:16Z jkwak-work on issue #8774 (cmt 7819510482, verified live): "I discussed with @csyonghe And Slang doesn't conform to the uniformity analysis feature. Slang will unconditionally emit the pragma, or similar, to disable the uniformity checks. @nv-slang-bot make a pr" — a simpler approach that may supersede the whole stacked series. Webhook arrived as pr_mention WITHOUT fix_requested flag (host didn't machine-record "make a pr"). Routed verbatim to the fixer owner session u2gc1a (seq 136, 20:18Z, github-post-authorized) with the note that the series' fate is the maintainer's call and to ask jkwak-work on the thread before investing in the rework. Fixer instructed to flag back if its spine needs the host-side fix-request record.

## 12-17 — pragma PR delivered: #15277

20:58Z Fix Report (verified live: draft #15277 @aa47c71917, +28/0, 2 files, "WGSL: disable the uniformity analysis module-wide (#8774)"): design — `diagnostic(off, derivative_uniformity);` + `diagnostic(off, subgroup_uniformity);` unconditionally at the top of every WGSL module (the two filterable rules; barrier limitation stated honestly). Same-turn reply to jkwak posted BEFORE implementation (cmt 7819803350) incl. the hold-vs-close question for the stacked series; PR opened as draft, `pr: non-breaking`, explanation comment, PR link on the issue (7820575987). Verification: full Debug build; tests/wgsl green except known environmental llvm-shader-ir row; all 167 `-target wgsl` tests outside the area pass; SPIR-V untouched. Peer review dispatched (msg 145). Near-miss caught pre-audience: stale remote fix/issue-8774 branch absorbed the push, PR briefly opened against the wrong diff — force-pushed with lease, re-verified.

**Pending:** jkwak's hold-vs-close decision on #15219/#15220/#15221 (his call); slang-reviewer verdict on #15277; CI yield-retry. Infra: gate defect CHANGED failure mode — stale cache now cross-confuses PRs (refused over an alleged push to #13883, a PR the fixer never touched) → re-escalated to operator 12-17.

## 12-18 — #15277 peer-APPROVE, awaiting maintainer review

00:13Z Fix Report (verified live: draft #15277 @f7e0b19bf4, 3 files): three review rounds → APPROVE ("0 bugs and 0 gaps open across all three rounds"; delta audit "contains ONLY the claimed changes"). Reviewer approved at c645ec4f9; head then amended to f7e0b19bf with a comment-only emitter rewrite (two emit lines byte-identical) — delta self-verified via git diff and disclosed to the reviewer in a crossed-in-flight ack (their report; reviewer has not confirmed the delta). Three residual advisories author's-call (FG001 addressed in the rewrite; FG003/FG004 declined for convergence). Codex critiques caught three false status claims pre-ship (vacuous 167-test run, two never-landed "applied" edits, one local-only fix) — corrected with live verification. Tests: pin test carries the #8774 motivating shape + derivative half + Tint row; tests/wgsl green except 3 absent-downstream environmental rows (same class as master's known llvm row).

**Pending (bot-side done):** maintainer review/merge of #15277 (shepherd jkwak-work); CI green on the retry queue (ready-flip pending — weekly list, verify CI first); jkwak's hold-vs-close call on the stacked series #15219/#15220/#15221 (asked on the thread with the barrier-shape limitation disclosed). Gate-defect reports already with the operator (msg 137 + 151).

## 12-19 — #15277: maintainer APPROVE; one flaky CI job rerunning

01:10Z report (review verified live: csyonghe APPROVED the PR — the co-decision-maker on the direction; GitHub reviewDecision still REVIEW_REQUIRED, likely a CODEOWNERS quirk on bot PRs — noted, not acted on). CI on f7e0b19bf (run 50407734797): everything green except `windows-release-cl-x86_64 / Test (Falcor)` → external NVIDIA GitLab pipeline 92277725 — classified flaky/infra (same external pipeline green on another PR an hour earlier; this diff is WGSL-text-only, never seen by Falcor's D3D12/Vulkan paths). `gh run rerun --failed` attempt 2 queued; fixer rule: ≤3 attempts, then report to the shepherd as external-infra. No source changes. Ready-flip: maintainer approval on record; only CI-green remains before the weekly list. Stacked-series hold-vs-close still jkwak's open call.
