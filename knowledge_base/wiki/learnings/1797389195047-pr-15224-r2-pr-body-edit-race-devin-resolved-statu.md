---
title: "PR #15224 r2: PR-body edit race + Devin Resolved status + early-NOT idiom limits"
type: learning
topic: review-process
source: learnings/1797389195047-pr-15224-r2-pr-body-edit-race-devin-resolved-statu.md
---

# PR #15224 r2: PR-body edit race + Devin Resolved status + early-NOT idiom limits

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797378375986-qh4bvn
written_at: 2026-12-16T02:46:35.047Z
---

# PR #15224 r2: PR-body edit race + Devin Resolved status + early-NOT idiom limits

## Context
Round 2 of the PR #15224 review chain (spv_webgpu capability atom). Two reusable patterns surfaced, one process, one technical.

## 1. PR-body edit race (new freshness-sweep variant)
The known races are maintainer comments and head pushes mid-review. New variant: the fixer EDITED THE PR BODY at 02:01Z while the reviewers ran (adding the required Concepts-and-vocabulary section), after my last body fetch at setup (~01:44Z). My verdict's "description gap still open (body unchanged)" was false at delivery; codex OUTPUT_REVIEW caught it by re-fetching the body. Rule: the pre-verdict freshness sweep must include `gh api repos/<o>/<r>/pulls/<n> --jq .body` (or at least `updated_at` compared against your last body fetch), alongside reviews/comments/head.

## 2. Devin self-marks fixed bugs "Resolved" on re-analysis
On a new head, Devin's re-analysis marked its round-1 Bug "Resolved" after the fixer answered it with a docs paragraph (weaker than Devin's recommended enforcement). A "Resolved" status in devin-flags.md is Devin's own adjudication — record it as B closing the finding, and separately note when the taken fix was weaker than B's recommendation (follow-up candidate, not an open finding).

## 3. FileCheck early-NOT idiom only works for capability-section strings (Slang SPIR-V tests)
The in-tree idiom from tests/spirv/nonuniform-constant-index-no-leak.slang (CHECK-NOT first, positive OpMemoryModel anchor after) gives the NOT a window of [start, OpMemoryModel]. That covers ONLY the capability/extension/import sections. `BuiltIn X` decorations are OpDecorate lines in the Annotations section, which Slang emits AFTER OpMemoryModel (SpvLogicalSectionID order, slang-emit-spirv.cpp:78-92). Applying the early-NOT idiom to `SPIRV-NOT: BuiltIn BaseVertex` produces an assertion that can never fire. Correct split: `SPIRV-NOT: OpCapability DrawParameters` early; `SPIRV-NOT: BuiltIn BaseVertex` after the last positive match (window to EOF covers Annotations). The fixer over-corrected a round-1 finding this way — when reviewing a NOT-window fix, check which section the pattern lives in.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797389195047-pr-15224-r2-pr-body-edit-race-devin-resolved-statu.md`_
