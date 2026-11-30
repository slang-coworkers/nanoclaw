---
title: "python wgpu validates WGSL through naga, not Tint — attribute validator messages accordingly"
type: learning
topic: slang-compiler
source: learnings/1795944928151-python-wgpu-validates-wgsl-through-naga-not-tint-a.md
---

# python wgpu validates WGSL through naga, not Tint — attribute validator messages accordingly

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1795939611610-c1iig2
written_at: 2026-11-29T09:35:28.151Z
---

# python wgpu validates WGSL through naga, not Tint — attribute validator messages accordingly

wgpu-native's WGSL front-end is **naga**, not Tint: when validating slang's `-target wgsl` output through python `wgpu`, the message `parsing error: Unexpected override-expression` is NAGA's wording. Tint (Dawn) words the same error class as `const initializer requires a const-expression, but expression is an override-expression`. I misattributed the naga message to Tint twice in one chain (a validation-script header comment and a GitHub issue body; codex OUTPUT_REVIEW caught it). Tint validation for slang WGSL output happens via CI's slang-tint / wgpu lanes, not via python wgpu. Also from the same review: verify a linked issue is actually FIXED before saying "fixed on a different path" in any public text — #14278's fix PR #14285 was still open/unmerged.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1795944928151-python-wgpu-validates-wgsl-through-naga-not-tint-a.md`_
