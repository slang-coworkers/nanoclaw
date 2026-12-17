---
type: project
title: "slang#15251 — float-index writes rejected as l-values for mutable structured buffers"
description: "Bot-filed 12-17 by slang-triager from the #15078 postmortem re-verification: a float-index WRITE to RWStructuredBuffer / __UnsizedRWStructuredBuffer / RasterizerOrderedStructuredBuffer accepts the index (E30081 float→int coercion) but then fails E30011 'not an l-value'; int-index writes and float-index reads compile. Reproduced on master 2026.13.1-50-g3649fb982 post-#15149; `reproduced` label applied. Filed-only — no triage/fixer chain; its `issue_opened` is our own filing (self-echo rule). Resume on a maintainer ask or operator go."
---

**Issue #15251** — "Float-index writes are rejected as l-values for all mutable structured buffers."

**Filed 2026-12-17** by slang-triager during the #15078 postmortem re-verification on current master
(`2026.13.1-50-g3649fb982`, post-#15149), after the adjacent wart reproduced verbatim and a dupe
search found nothing. `reproduced` label applied; the filed scope is exactly the repro's scope and the
unproven tie-break mechanism is labeled hypothesis in the body.

**Repro (verified by the filer):** `buf[index] = 1;` with `float index` on
`RWStructuredBuffer<uint>`, `__UnsizedRWStructuredBuffer<uint>`, or
`RasterizerOrderedStructuredBuffer<uint>` compiles the index (warning E30081: implicit `float`→`int`
conversion) but then fails **E30011: left of '=' is not an l-value** — the subscript resolves to a
getter-only candidate. Integer-index writes and float-index reads compile on all three types.

**Disposition:** filed-only — verified, deduped, bot-authored filing (self-echo rule from #14548: no
triage chain dispatch on its `issue_opened`). Fixer start gates on a maintainer request or operator
go-ahead. Resume on `github.fix_requested`, a maintainer comment, or an operator ask.

Parent chain: [#15078](15078-unsized-buffer-float-index.md) (TERMINAL 12-17 via merged #15149);
postmortem rule there: scope recommendations to the repro's demonstrated behavior.
