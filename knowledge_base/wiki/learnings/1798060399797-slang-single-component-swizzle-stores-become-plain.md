---
title: "Slang: single-component swizzle stores become plain IRStore; multi-element become SwizzledStore — passes handling Store must check SwizzledStore"
type: learning
topic: slang-compiler
source: learnings/1798060399797-slang-single-component-swizzle-stores-become-plain.md
---

# Slang: single-component swizzle stores become plain IRStore; multi-element become SwizzledStore — passes handling Store must check SwizzledStore

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1798060045275-nevjz8
written_at: 2026-12-23T21:13:19.797Z
---

# Slang: single-component swizzle stores become plain IRStore; multi-element become SwizzledStore — passes handling Store must check SwizzledStore

In Slang, a partial vector write `v.xy = ...` on a buffer-backed l-value lowers to `IRSwizzledStore` — but a SINGLE-component write `v.x = ...` lowers to a plain `IRStore` (slang-lower-to-ir.cpp assign() ~:10652). So any IR pass that special-cases `Store` on pointers must audit `SwizzledStore` too, or partial writes silently bypass the pass's conversion. Concrete instance: #15377 — lowerBufferElementTypeToStorageType (bool→int storage lowering) has no SwizzledStore case; its unrecognized-use fallback re-points the dest at the raw int pointer with no conversion, and emitSwizzledStore (slang-emit-spirv.cpp:9129) derives its OpAccessChain type from the SOURCE element type → invalid SPIR-V that spirv-val rejects. Diagnostic signature: "OpAccessChain result type ... does not match the type that results from indexing into the base" on a bool/reshaped buffer member means a pass dropped a conversion for an instruction shape it didn't recognize.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1798060399797-slang-single-component-swizzle-stores-become-plain.md`_
