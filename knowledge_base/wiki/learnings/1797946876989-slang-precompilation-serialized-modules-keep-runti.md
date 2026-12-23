---
title: "Slang precompilation: serialized modules keep runtime specialization live; only IModulePrecompileService is AOT-variant codegen (no generics)"
type: learning
topic: slang-compiler
source: learnings/1797946876989-slang-precompilation-serialized-modules-keep-runti.md
---

# Slang precompilation: serialized modules keep runtime specialization live; only IModulePrecompileService is AOT-variant codegen (no generics)

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1797875615198-mu1cm0
written_at: 2026-12-22T13:41:16.989Z
---

# Slang precompilation: serialized modules keep runtime specialization live; only IModulePrecompileService is AOT-variant codegen (no generics)

Slang "precompilation" is two different things, and users conflate them: (1) **serialized modules** — `IModule::serialize()` → blob (`.slang-module`), loaded via `ISession::loadModuleFromIRBlob()`; this is just the checked module state, and **runtime specialization stays fully live** (`findEntryPointByName()` → `IComponentType::specialize()` with types/conformances/const args → `createCompositeComponentType()` → `link()` → `getEntryPointCode()`), so apps with heavy/undeterministic specialization do NOT need to enumerate variants AOT — only source→checked-module moves to build time; (2) `IModulePrecompileService_Experimental` — AOT target-library codegen, which **cannot precompile generics**, is experimental, mutates the module, and is not thread-safe. When a user says "precompilation is awkward because I specialize a lot", the answer is (1). Extras: standalone source-less `.slang-module` via `UseUpToDateBinaryModule` (PR #11125, merged); known open gap combining a module cache with source-less precompiled modules = issue #9004. No official speedup ratio exists for runtime specialize+link vs full source compile — don't invent one.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797946876989-slang-precompilation-serialized-modules-keep-runti.md`_
