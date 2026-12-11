---
type: triage
---

# Triage: shader-slang/slang#15041 — GLSL: `#extension GLSL_EXT_buffer_reference_uvec2` has a wrong name, and glslang rejects it
Date: 2026-12-11T02:30Z | bug | medium | P2 | target-emit (GLSL)

## What's broken
73 declarations in `source/slang/glsl.meta.slang` carry `__glsl_extension(GLSL_EXT_buffer_reference_uvec2)`.
The real GLSL extension is `GL_EXT_buffer_reference_uvec2` (no `GLSL_` prefix). The GLSL emitter
writes the marker name verbatim into `#extension <name> : require`; glslang rejects
`GLSL_EXT_buffer_reference_uvec2` as unknown. slangc exits 0 unless `-validate-with-downstream-compiler`.
Typo present since SER EXT support (PR #9230, commit 18d0a3a39), survived revert/re-enable (#9375/#9504).
Not a regression — never validated downstream. No duplicates/PRs found.

## Repro (verified on master 2c6681125, 2026-12-11)
```
slangc -lang glsl hitobject.slang -stage raygeneration -entry main -target glsl \
  -capability GL_EXT_shader_invocation_reorder -validate-with-downstream-compiler
```
hitobject.slang = reporter's snippet (hitObjectRecordEmptyEXT/hitObjectIsEmptyEXT).
Verified: emits `#extension GLSL_EXT_buffer_reference_uvec2 : require`; exit 0 without validation,
exit 2 with (glslang: extension not supported). glslang's vendored extension table accepts exactly
`GL_EXT_buffer_reference_uvec2` (external/glslang/.../Versions.cpp:1076) → rename is sufficient at
the extension line; whether further glslang errors follow is open (reporter did not check).

## Codebase digest
- `source/slang/glsl.meta.slang` — 73× `__glsl_extension(GLSL_EXT_buffer_reference_uvec2)`, lines
  5725–7131 (the SER/hitObject EXT intrinsic block). Only misspelled extension: no other `GLSL_EXT_*` exists.
- `source/slang/slang-capabilities.capdef:1135` — alias `GL_EXT_buffer_reference_uvec2` is CORRECT;
  capdef is not the emit source.
- Parser: `slang-parser.cpp` (~10839) parses `__glsl_extension(NAME)`; lowers to
  IRRequireGLSLExtensionDecoration; emitted verbatim by GLSLSourceEmitter::_requireGLSLExtension →
  GLSLExtensionTracker::requireExtension (slang-emit-glsl.cpp ~163 / slang-extension-tracker.cpp).
  No name validation/mapping anywhere (DeepWiki confirmed).
- Tests in master: tests/glsl-intrinsic/raytracing/glsl-rayGen.slang and ser-ext-all-functions.slang
  emit this GLSL today; their CHECK lines don't pin the extension name. Reporter's WIP (NOT in master)
  adds `-validate-with-downstream-compiler` + `no-downstream-validation` markers to these tests.

## Candidate approaches
### Approach A: mechanical rename (recommended)
- Where: source/slang/glsl.meta.slang, 73 sites (single identifier rename).
- Behaviour delta: emitted `#extension GL_EXT_buffer_reference_uvec2 : require`; glslang accepts.
- Tradeoffs: none; zero C++ changes; meta-module rebuild needed (touch + generate_core_module_headers + slangc).
- Risk: none identified. Optionally pin name with a CHECK_GLSL line in ser-ext-all-functions.slang.
### Approach B: emit-time validation of extension names
- Where: slang-extension-tracker.cpp / parser — warn on names not matching `GL_*` pattern or unknown list.
- Tradeoffs: over-engineering for a typo; verbatim emission is the design (~300 uses). Possible follow-up lint only.
- Risk: false positives on vendor/future extensions; rejected for this fix.
### Approach C: patch vendored glslang to accept GLSL_EXT_*
- Wrong layer, downstream dep; rejected.

## Recommended path
Approach A — rename `GLSL_EXT_buffer_reference_uvec2` → `GL_EXT_buffer_reference_uvec2` in
source/slang/glsl.meta.slang (73×). Rebuild: `cmake -E touch source/slang/glsl.meta.slang &&
cmake --build --preset release --target generate_core_module_headers && --target slangc`.
Size: ~73 changed lines, one file (+ optional test CHECK line). Single PR, no stack.
Accept when: (1) grep finds 0 `GLSL_EXT_` in glsl.meta.slang; (2) repro emits the correct
`#extension GL_EXT_buffer_reference_uvec2 : require`; (3) repro with -validate-with-downstream-compiler
exits 0; (4) slang-test passes on tests/glsl-intrinsic/raytracing/{glsl-rayGen,ser-ext-all-functions}.slang;
(5) if reporter's downstream-validation PR landed first, remove the `no-downstream-validation` markers
from those two tests. Watch: verify no further glslang errors surface after the rename (reporter's open question).

## Sources
- Reproduced locally on 2c6681125 (fresh slangc, both with/without -validate-with-downstream-compiler).
- DeepWiki: extension names stored/emitted verbatim, no known-name validation; -capability never emits #extension.
- git log -S: introduced 18d0a3a39 (PR #9230), re-enabled d4803234f (PR #9504).
