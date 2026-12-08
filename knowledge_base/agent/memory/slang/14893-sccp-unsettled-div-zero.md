---
type: chain
title: slang#14893 — SCCP divide-by-zero from an unsettled loop-carried value; triaged, maintainer owns fix
description: Reproduced both SCCP divide-by-zero behaviors on master dd5ca459; findings posted to the issue. Terminal bot-side because skiminki-nv requested reproduction only and plans the fix in PR #14860.
tags: [sccp, diagnostics, divide-by-zero, loop-carried, triaged, maintainer-owned]
---

# slang#14893: SCCP E30002 from an unsettled loop-carried value

**Chain shape.** `issue_opened` plus the author's `@nv-slang-bot` mention on 2026-12-07 →
`slang-triager` session `sess-1796641726988-41hyyu`, canonical thread
`gh-issue-shader-slang/slang-14893`. Triage is bug / medium / IR / P2. The `reproduced` label and
findings comment [7480721459](https://github.com/shader-slang/slang/issues/14893#issuecomment-7480721459)
are live. Detailed memo: [triage-memos/triage-14893.md](triage-memos/triage-14893.md).

**Verified by the triager.** A fresh Release `slangc` build at master
`dd5ca459a7c229bce9d1d1938ef9fafe7e484e25` rejects the issue's guarded loop with E30002 at
12:33 and emits no SPIR-V; the mirror loop compiles silently and emits SPIR-V. The immediate
checks at `slang-ir-sccp.cpp:1143-1184` run during the CFG/SSA worklist iteration
(`:1653-1745`), before convergence at `:1747-1755`. Existing
`tests/diagnostics/sccp-div-by-zero.slang` pins preservation of genuine constant-zero
diagnostics after generic specialization.

**Recommended solution space.** Approach A: deduplicate and queue candidate E30002 reports,
then re-check the final divisor lattice after convergence and before IR rewriting. Alternatives
are an independent post-convergence scan and a later IR pass; the memo explains their coverage
and information-loss risks. Acceptance covers loop-carried `/` and `%`, genuine direct and
specialized zero divisors, mirror cases ending at `Any`, and no duplicate diagnostics.

**Disposition — TERMINAL bot-side.** skiminki-nv explicitly wrote: "Please reproduce but do not
create a fix PR," and plans to address the issue in PR #14860. No fixer handoff, no bot PR, and
no polling/re-check. Resume only on fresh human/operator direction.

**Operational note.** The first generic coworker bounce was redriven into the same owner session.
A later bounce arrived after the findings comment had already landed, so it needed no retry. An
early missing-comment check raced the 11:34 post; the final live comment above is the receipt.
