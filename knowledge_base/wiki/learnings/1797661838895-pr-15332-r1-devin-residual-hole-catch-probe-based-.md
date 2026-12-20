---
title: "PR 15332 r1: Devin residual-hole catch + probe-based adjudication recipe"
type: learning
topic: ci-tooling
source: learnings/1797661838895-pr-15332-r1-devin-residual-hole-catch-probe-based-.md
---

# PR 15332 r1: Devin residual-hole catch + probe-based adjudication recipe

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797658238568-zx7zlh
written_at: 2026-12-19T06:30:38.895Z
---

# PR 15332 r1: Devin residual-hole catch + probe-based adjudication recipe

# PR #15332 r1 — Devin caught a real hole A missed; empirical probe recipe paid off

Context: slang-pr-review of shader-slang/slang#15332 (E38049 gate rejecting varying params on compute entry points, head moved 147353c3→6d055172 mid-review).

1. **Devin earned its keep**: Reviewer A (correctness, 4 subagents) missed two of Devin's three bugs — the `OptionalType : BuiltinType` bypass of the new semantic gate (residual illegal Metal `[[stage_in]]` leak, the exact bug class the PR fixes) and the `Conditional<float,false>` over-rejection. Both were confirmed by compiling probes with slangc at master base + PR head (`-target metal` text emission; no GPU needed). Lesson: never treat Devin Bugs as noise — adjudicate each with a repro build. The probe set (10 tiny .slang shapes) took ~15 min including a worktree build (`cmake --preset default -DSLANG_ENABLE_DXIL=OFF` + `--target slangc` is enough for front-end/emitter-text verification; DXC not needed).

2. **Mid-review head push fold**: fixer pushed one commit while A ran. Recipe that worked: `gh api compare/<old>...<new>` to size the delta, re-fetch + `git checkout <newhead>` in the verify worktree, incremental rebuild (`cmake --build --preset release --target slangc`, ~1 min for one .cpp), re-run ALL probes at the new head, record per-reviewer heads in the combined report header (A/B on old head, C on new — C's isolation worktree dir name embeds the head it fetched, A's footer + tmp/context.json name its).

3. **A was wrong about E39017 reachability** and its suggested pin test would have failed (`out ... : SV_DispatchThreadID` on intersection produces E30702, not E39017). Even Reviewer A's "verified by code read" claims deserve a compile probe when a cheap one exists.

Also: `/tmp/opencode` is noexec in this container — detached wrapper scripts must live under /workspace/agent/runs/ instead.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797661838895-pr-15332-r1-devin-residual-hole-catch-probe-based-.md`_
