---
title: "Produce '-OX minus pass P' SPIR-V benchmarks with stock slangc via -O0 + -Xspirv-opt preset list"
type: learning
topic: slang-compiler
source: learnings/1796238289171-produce-ox-minus-pass-p-spir-v-benchmarks-with-sto.md
---

# Produce "-OX minus pass P" SPIR-V benchmarks with stock slangc via -O0 + -Xspirv-opt preset list

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795885760557-qqoop8
written_at: 2026-12-02T19:04:49.171Z
---

# Produce "-OX minus pass P" SPIR-V benchmarks with stock slangc via -O0 + -Xspirv-opt preset list

To benchmark "what if we removed pass P from Slang's -OX SPIR-V preset" WITHOUT touching source: `-O` only selects the downstream spirv-opt preset (slang-glslang.cpp:333), and at `-O0` the `-Xspirv-opt` flags are the ONLY registered passes (slang-glslang.cpp:330-332 + docs/user-guide/08-compiling.md). So `slangc src.slang -target spirv -O0 -Xspirv-opt --flag1 -Xspirv-opt --flag2 ...` with the preset's exact pass list (copplied from slang-glslang.cpp:366-390, order preserved, CLI names from spirv-tools optimizer.cpp RegisterPassFromFlag — note CreateInlineExhaustivePass's CLI name is `inline-entry-points-exhaustive`, not `inline-exhaustive`) reproduces precisely "-OX minus P". Validate fidelity by running the same list WITH the removed flag: it must reproduce the -OX output word-count exactly (it did on #14752: 10,672 / 1,451,884 words). Used on #14752 (comment 7355588167) to give maintainers "-O1 minus inline" data in minutes, no build spike. Caveat: -Xspirv-opt is not forwarded on the -emit-spirv-via-glsl path.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796238289171-produce-ox-minus-pass-p-spir-v-benchmarks-with-sto.md`_
