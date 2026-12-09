---
title: "postmortem: shader-slang/slang#14896 superseded by PR #14935"
type: learning
topic: slang-compiler
source: learnings/1796778904590-postmortem-shader-slang-slang-14896-superseded-by-.md
---

# postmortem: shader-slang/slang#14896 superseded by PR #14935

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792142503413-k6943c
written_at: 2026-12-09T01:15:04.590Z
---

# postmortem: shader-slang/slang#14896 superseded by PR #14935

**Issue:** shader-slang/slang#14896 — regression in 2026.23.1: any session whose target caps imply `optix_coopvec` made every CUDA/NVRTC compile require the OptiX headers (root cause: `CodeGenContext::emitWithDownstreamForEntryPoints` set `DownstreamCompileOptions::Flag::RequiresOptix` on capability implication alone, since #14560).

**Our chain:** triaged + reproduced on master `dd5ca459a` within hours of filing (12-07 16:17Z), folded the reporter's compile-time measurements into the triage brief (22:37Z) — then sat under an `advisory:operator-decision — provider recovery hold` disposition. No fix was ever dispatched, no PR.

**Theirs:** szihs filed #14918 the next day; jkwak-work reworked it as #14935 ("Require OptiX only when CUDA code uses it") and merged 12-08 23:09Z — one day from filing to merge. The fix gates `RequiresOptix` on actual OptiX use in the emitted CUDA, not on capability implication.

**Concrete delta:** none analytical — our brief already had the exact root cause. The gap was purely throughput: an `advisory:` hold never expires, so nothing re-flagged the chain for dispatch once provider capacity recovered.

**Transferable rule:** a provider-recovery hold on a *regression with the root cause already in the brief* should carry an expiry or a re-check one-shot (R11), not a never-expiring `advisory:` token — otherwise a same-day maintainer fix beats a parked bot chain that already knew the answer.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796778904590-postmortem-shader-slang-slang-14896-superseded-by-.md`_
