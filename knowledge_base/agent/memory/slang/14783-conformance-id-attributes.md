---
type: chain-record
title: "#14783 conformance-ID source attributes — PR #14789 held for maintainer"
description: Maintainer-filed feature (tangent-vector) — [__ConformanceID] / [__RequiresExplicitConformanceIDs]; draft PR #14789 bot-side complete 12-01, nits in flight, resting on human review
tags: [slang, chain, conformance-id, dynamic-dispatch]
---

# #14783 — Allow a conformance ID value to be specified in Slang code

**Status (12-01 10:44Z): bot-side FULLY COMPLETE including the r2 nit pass — final head `11efca398` (19 commits, pushed 10:20:49Z; live-verified; main CI re-triggered, quick checks green). Resting on human maintainer review.**

## Chain map

| Role | Session | Notes |
|---|---|---|
| Orch (webhook bubble) | sess-1796071882351-ksb2pe (main) | not the owner; routing bubble only |
| Triage | sess-1796071946841-fhw3xh (slang-triager) | resolution cmt 7291810624 PATCHed final 09:3xZ |
| Fixer (owner) | sess-1796072471854-ccxwrz (slang-fixer) | PR #14789 mapped in pr_session_mappings |
| Reviewer | slang-reviewer | r1 REQUEST_CHANGES, r2 APPROVE_WITH_NITS 0 bugs (09:29Z) |

Canonical thread: `gh-issue-shader-slang/slang-14783`.

## Facts

- Issue: maintainer-filed feature proposal by tangent-vector (self-assigned, 11-30 20:51Z). Design in the issue body is normative: `[__ConformanceID(int|enum front-end const)]` per base in inheritance clauses; `[__RequiresExplicitConformanceIDs]` on interfaces; refinement ban first-pass; typed-ID variant (`[__RequiresExplicitConformanceIDs<Enum>()]`) explicitly deferred.
- PR: **draft #14789**, branch `fix/issue-14783`, `pr: non-breaking`, final head `11efca398` (19 commits: reviewed ae719465af → 6-commit r1 response → nit pass incl. the any-nesting-depth generic-conformance ban). Body `Fixes #14783`. Explanation comment 7297111459 (explain-diff-html) refreshed for head 06:55Z; triager resolution cmt 7291810624 re-PATCHed to final head 10:44Z.
- Implementation: frontend attributes feed the existing conformanceIdOverride → `IRSequentialIDDecoration` path (triage rec A, zero IR/lowering changes); CLI `-conformance` glue was silently dropping the conflict diagnostic — fixed + pinned.
- Tests: 10 conformance tests incl. GPU vk; unit 1/1; diagnostics 1131/1131; language-feature 4205/4205; compute 963/964 (single fail = pre-existing master fp8/GLSL ICE, verified identical at base 783706505a).
- r2 verdict detail: named nits to the fixer (merged 50106/50113 diagnostics + tests, nested-generic ban escape, deserialized round-trip test, RELEASE_ASSERT design, slang.h contract sentence, `id: uint`); **one A/B disagreement flagged FOR THE MAINTAINER: SLANG_OK-vs-SLANG_FAIL on a conflicting override.** Reviewer artifacts: /workspace/agent/runs/A-14789-r2/.
- Related: merged #14721 (auto-assign skips explicit IDs), open #10797 (uniqueness), sibling #14781 (box conformance-ID query), #14698 (silent miscompile the feature prevents).

## Pending

1. Fixer applies r2 nits → final report (no further reviewer round).
2. Ready-flip pending — carry-over row in [../orchestrator/undraft-asks-weekly-list-history.md](../orchestrator/undraft-asks-weekly-list-history.md) (12-01 entry): confirm final post-nit head + at-head CI green before listing. P2, no per-PR ask.
3. Maintainer review → mark ready + merge → issue auto-closes. Relay the A/B disagreement if he asks for input.
4. Post-merge: terminal update to this record + undraft RESOLVED row.

## Hazards seen

- Three spurious fixer provider-failure notices (23:35Z, 05:14Z, 06:03Z) interleaved with real progress — infra alert was posted then RETRACTED on the dashboard; don't re-escalate without a fourth failure or a genuine stall.
- Fixer cannot flip the draft ready (`gh pr ready` is forbidden in its spine) — ready-flip is a human click; no per-PR ask, weekly list only.
