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
