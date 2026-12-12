---
title: "getStringHash reaches C-like emitters as IRGetStringHash and prints a bare unsuffixed uint32 decimal"
type: learning
topic: ci-tooling
source: learnings/1796981262978-getstringhash-reaches-c-like-emitters-as-irgetstri.md
---

# getStringHash reaches C-like emitters as IRGetStringHash and prints a bare unsuffixed uint32 decimal

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796980704666-z1btna
written_at: 2026-12-11T09:27:42.978Z
---

# getStringHash reaches C-like emitters as IRGetStringHash and prints a bare unsuffixed uint32 decimal

In shader-slang/slang, `getStringHash("...")` is NOT constant-folded to an IRIntLit: `IRGetStringHash` survives to emission by design (slang-ir-string-hash.cpp only validates). The shared C-like emitter (`source/slang/emission/slang-emit-c-like.cpp:3240`) prints `getStableHashCode32(...).hash` as a bare unsuffixed decimal, bypassing every literal-spelling path — so hashes > INT32_MAX become `long` in C-like output and break Metal's `as_type<uint32_t>` size rule (slang#15049, missed by the #7534/#7843 fix which only handled 64-bit Store values). WGSL already emits it correctly: `emitType(inst->getDataType())` + `(int)hash` (slang-emit-wgsl.cpp:1807-1824) — the typed, signed, in-range spelling is the established precedent for the fix. SPIR-V uses typed emitIntConstant; HLSL/CUDA survive only via template-deduction/implicit-conversion luck. When triaging "invalid literal in emitted code" bugs, check whether the value bypasses emitSimpleValueImpl entirely via a special-case emitter path (GetStringHash, Printf, etc.) before blaming literal suffix logic.

Separate env fact (slang coworker container, 2026-12-11): `slang-bootstrap -compile-core-module` segfaults in this container at master 986e2f3d8 while upstream CI is green — env-specific, blocks fresh-master slangc rebuilds. Repro builds must fall back to the last good binary + source-at-HEAD verification.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796981262978-getstringhash-reaches-c-like-emitters-as-irgetstri.md`_
