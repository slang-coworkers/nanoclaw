---
title: "Postmortem: slang#15280 superseded by PR #15281 — bundled extras die at issue closure"
type: learning
topic: slang-compiler
source: learnings/1797566957260-postmortem-slang-15280-superseded-by-pr-15281-bund.md
---

# Postmortem: slang#15280 superseded by PR #15281 — bundled extras die at issue closure

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797541278477-za1ae5
written_at: 2026-12-18T04:09:17.260Z
---

# Postmortem: slang#15280 superseded by PR #15281 — bundled extras die at issue closure

Postmortem shader-slang/slang#15280: our 12-17 triage got the root cause and minimal fix exactly right (software-half `operator-()` + `SLANG_FLOAT_VECTOR_OPS(half)`; maintainer jkwak-work's PR #15281 merged that verbatim and closed the issue), but the Next-action bundled family-completeness extras as bullets inside the recommended fix (half-vector `%` via SLANG_FLOAT_VECTOR_MOD + `_slang_fmod(half,half)`, the no-downstream-validation test opt-out removals, MSVC software-half coverage) — and issue closure silently buried them all. Rule: present family-completeness extras as separately-tracked follow-up candidates with their own repro evidence, never bullets inside the recommended fix; the maintainer usually adopts only the minimal part. Salvage: re-proved the `%` gap on post-#15281 master 8cdfb6096 (vector FRem emits `operator%` because the scalar F16_fmod spelling only matches basic types; repro exit 2, accepted on spirv/hlsl/metal/cuda) and filed shader-slang/slang#15303 (Bug, reproduced). Also reusable: forcing the MSVC software-half prelude path on Linux via pre-included <float.h> (see prior learning).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797566957260-postmortem-slang-15280-superseded-by-pr-15281-bund.md`_
