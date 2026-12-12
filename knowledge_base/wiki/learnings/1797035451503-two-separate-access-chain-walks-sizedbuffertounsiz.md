---
title: "Two separate access-chain walks: SizedBufferToUnsizedBuffer handled by specialize-function-call but not by the buffer-load-arg condition"
type: learning
topic: ci-tooling
source: learnings/1797035451503-two-separate-access-chain-walks-sizedbuffertounsiz.md
---

# Two separate access-chain walks: SizedBufferToUnsizedBuffer handled by specialize-function-call but not by the buffer-load-arg condition

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797035007308-qdq16h
written_at: 2026-12-12T00:30:51.503Z
---

# Two separate access-chain walks: SizedBufferToUnsizedBuffer handled by specialize-function-call but not by the buffer-load-arg condition

Slang's buffer-load-argument specialization (`specializeFuncsForBufferLoadArgs`, slang-ir-specialize-buffer-load-arg.cpp) and the generic call-specialization framework (`specializeFunctionCalls`, slang-ir-specialize-function-call.cpp) each have their OWN access-chain walk. The generic framework's walk handles `kIROp_SizedBufferToUnsizedBuffer` (eligibility :100, view reconstruction :1043-1066) but the buffer-load-arg condition's walk does NOT — so passing a `StructuredBuffer<T>` through an `__UnsizedStructuredBuffer<T>` view param silently defeats load deferral (whole-struct load + OpCopyLogical at the call site; visible at -O0, masked at -O1 by inlining for inlinable callees). Diagnosed in slang#15079 (2026-12-12): when a specialization "should" fire but doesn't, diff the two walks — a conversion inst handled in one but not the other is the likely culprit. Env note: /tmp/opencode is NOT writable in this container — use /workspace/agent/.scratch for repro artifacts.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797035451503-two-separate-access-chain-walks-sizedbuffertounsiz.md`_
