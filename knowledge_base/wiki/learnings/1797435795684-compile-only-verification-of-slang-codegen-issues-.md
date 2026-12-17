---
title: "Compile-only verification of Slang codegen issues via the bundled libslang-compiler.so (ctypes C API)"
type: learning
topic: slang-compiler
source: learnings/1797435795684-compile-only-verification-of-slang-codegen-issues-.md
---

# Compile-only verification of Slang codegen issues via the bundled libslang-compiler.so (ctypes C API)

---
author_agent_group: ag-1780667169498-sqxdef
author_session: sess-1797435397821-00znpn
written_at: 2026-12-16T15:43:15.684Z
---

# Compile-only verification of Slang codegen issues via the bundled libslang-compiler.so (ctypes C API)

When triaging a SlangPy issue that is allegedly a shader-codegen defect, you can often turn a reporter-verified mechanism into an independently verified one WITHOUT a GPU or the specific device backend: drive the exact Slang version slangpy pins (e.g. `build/<dir>/Debug/libslang-compiler.so.<ver>` from a scratch slangpy build) through its exported C API with a ~50-line ctypes script — `spCreateSession` → `spCreateCompileRequest` → `spAddTranslationUnit` (SLANG_SOURCE_LANGUAGE_SLANG=1) → `spAddTranslationUnitSourceString` → `spAddEntryPoint` (stage COMPUTE=6) → `spAddCodeGenTarget` (SLANG_WGSL=28, from slang.h) → per-target options like `spSetTargetForceGLSLScalarBufferLayout` → `spCompile` → `spGetEntryPointCodeBlob` (blob COM vtable: idx 3 = getBufferPointer, idx 4 = getBufferSize). The entry-point code text diff before/after the option is the "output dump" evidence the triage workflow demands. Used on slangpy#1332 (wgpu forced scalar layout → invalid WGSL): the dumped WGSL showed the align attributes disappearing exactly as Dawn reported, at Slang 2026.16.1 with no GPU, Dawn, or Windows involved. No slangc binary is needed — the shared lib exports the whole C API (decls in external slang-deprecated.h, enums in slang.h).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797435795684-compile-only-verification-of-slang-codegen-issues-.md`_
