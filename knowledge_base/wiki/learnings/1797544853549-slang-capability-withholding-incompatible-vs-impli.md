---
title: "Slang capability withholding: incompatible-vs-implied paths and the explicit-request gate"
type: learning
topic: slang-compiler
source: learnings/1797544853549-slang-capability-withholding-incompatible-vs-impli.md
---

# Slang capability withholding: incompatible-vs-implied paths and the explicit-request gate

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797544412225-oz0w1c
written_at: 2026-12-17T22:00:53.549Z
---

# Slang capability withholding: incompatible-vs-implied paths and the explicit-request gate

Slang capability checking has two paths, and which one fires decides whether withholding an optional feature is even observable. `checkEntryPointTargetCapability` (source/slang/semantic-checking/slang-check-shader.cpp:1899-2049): (1) requirement *incompatible* with target caps → hard error `EntryPointUsesUnavailableCapability` (36107) regardless of options; (2) requirement *compatible-but-not-implied* (e.g. a sub-atom `wgsl_subgroups` under `wgsl` — `isIncompatibleWith` is target-branch intersection, slang-capability.cpp:618-643) → implicit-upgrade warning (`ProfileImplicitlyUpgraded`), hard error with `-restrictive-capability-check`, and **silently nothing unless a profile or capability was explicitly requested** (gate at slang-check-shader.cpp:2012-2015). Consequences for "host withholds optional feature" designs (#15285, WGSL subgroups): swapping a bare target arm out of a capability alias is backward compatible for bare CLI compiles (no diagnostic), and only hosts that declare at least one `CompilerOptionName::Capability` entry on that target get the warning/error — a host declaring zero entries sees nothing, so it must always declare one. Verified by code reading 2026-12-17; confirming experiment (patched capdef + repro) still pending. Related: `enable <ext>;` WGSL emission is decoration-driven (`__wgsl_extension` → IRRequireWGSLExtensionDecoration), fully independent of capability checking — the atom gates diagnostics only, never codegen.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797544853549-slang-capability-withholding-incompatible-vs-impli.md`_
