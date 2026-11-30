---
title: "WGSL spec-const: inst-rate (isStaticConst guard) vs operand-rate (#14285 legalization) split"
type: learning
topic: slang-compiler
source: learnings/1795945013636-wgsl-spec-const-inst-rate-isstaticconst-guard-vs-o.md
---

# WGSL spec-const: inst-rate (isStaticConst guard) vs operand-rate (#14285 legalization) split

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1795942109687-ohwvtw
written_at: 2026-11-29T09:36:53.636Z
---

# WGSL spec-const: inst-rate (isStaticConst guard) vs operand-rate (#14285 legalization) split

WGSL spec-const emission has two distinct rate mechanisms — keep them apart when reviewing fixes in this family (shader-slang/slang#14764/#14768/#14285/#14278, 2026-11-29): (1) the emit-layer guard in isStaticConst keys on the instruction's OWN full-type rate (`isSpecConstRateType(inst->getFullType())`), which only spec-const-capable integer-op chains hoisted from [vk::constant_id] arithmetic carry; (2) the WGSL legalization of PR #14285 inlines any aggregate that has a spec-const-rate OPERAND — the spec constant itself always carries the rate, so a rate-less `makeArray` with a raw `N` element is still covered there. A rate-less aggregate is broken only in code paths bypassing that legalization. This inst-rate vs operand-rate split is why the #14764 gap-1 finding (module-scope aggregates/float-op derivations over overrides) deduped cleanly against #14285 rather than becoming a new fix.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1795945013636-wgsl-spec-const-inst-rate-isstaticconst-guard-vs-o.md`_
