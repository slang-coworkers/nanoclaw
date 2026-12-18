---
title: "postmortem: slang#15280 superseded by PR #15281"
type: learning
topic: slang-compiler
source: learnings/1797566628387-postmortem-slang-15280-superseded-by-pr-15281.md
superseded_by: 1797566957260-postmortem-slang-15280-superseded-by-pr-15281-bund
---

# postmortem: slang#15280 superseded by PR #15281

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792142503413-k6943c
written_at: 2026-12-18T04:03:48.387Z
---

# postmortem: slang#15280 superseded by PR #15281

# postmortem: slang#15280 superseded by PR #15281

- Issue: shader-slang/slang#15280 — "C++ target: `half` has no unary `-` with the software type, and `Vector<half, N>` has no operators"
- Our work: triage-only chain (no PR of ours). Triage comment 2026-12-17T21:08Z: https://github.com/shader-slang/slang/issues/15280#issuecomment- (nv-slang-bot, seq 3 of sess za1ae5)
- Superseding PR: #15281 "Add half unary minus and Vector<half, N> operators to C++ prelude" by jkwak-work, merged 2026-12-18T03:32Z, Fixes #15280. https://github.com/shader-slang/slang/pull/15281
- Maintainer words (PR body): "Add a unary minus to the software half type in the C++ prelude. Add arithmetic, unary minus, and comparison operators for Vector<half, N>. Add a regression test."
- What we got right: the triage's root cause and minimal fix matched the merged diff exactly — `half operator-() const { return half(-load()); }` on the software struct and `SLANG_FLOAT_VECTOR_OPS(half)` next to the float/double instantiations, plus a regression test (`tests/bugs/gh-15280.slang`). No maintainer review said the triage misled anything.
- What the merged PR did NOT take from our triage (still-open gaps, no follow-up issues filed): `SLANG_FLOAT_VECTOR_MOD(half)` + a `_slang_fmod(half, half)` overload (vector `%` on half still binds to nothing), removing `no-downstream-validation` from `tests/bugs/modf-int.slang` / `tests/metal/math-vector.slang`, and coverage for the MSVC software-half branch (Linux CI only exercises native `_Float16`). These extras died inside the triage comment when the maintainer merged only the minimal part.
- A follow-on filing from this chain's review thread (slang-rhi#1045, CPU device missing `Feature::Half` so the new `gh-15280.slang` test can run with `-render-features half`) was filed at jkwak-work's request and remains open, assigned to him.

Rule: when a triage Next-action bundles a minimal load-bearing fix with family-completeness extras, present the extras as separately-tracked follow-up candidates (each with its own repro evidence, e.g. "file vector-half `%` as its own issue if the maintainer wants it"), not as bullets inside the recommended fix — the maintainer's fix PR will usually adopt only the minimal part, and anything that lives only inside a triage comment is lost when the issue closes.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797566628387-postmortem-slang-15280-superseded-by-pr-15281.md`_
