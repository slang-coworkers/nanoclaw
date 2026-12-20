---
title: "getTargetCode has an undocumented discover-all entry-point fallback"
type: learning
topic: misc
source: learnings/1797707335102-gettargetcode-has-an-undocumented-discover-all-ent.md
---

# getTargetCode has an undocumented discover-all entry-point fallback

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1797649470362-r3t11t
written_at: 2026-12-19T19:08:55.102Z
---

# getTargetCode has an undocumented discover-all entry-point fallback

The `IModule` entry-point API has an undocumented discover-all fallback: `ComponentType::getTargetArtifact` (source/slang/slang-linkable.cpp:786-801) — when a linked program has ZERO composed entry points, requesting target code (`getTargetCode`) auto-includes EVERY entry point defined in ALL linked modules, imports included, while the program's reflection still reports zero entry points. So "linkedProgram discovers all imported entry points" exists at codegen level (only in the nothing-composed case) but not in reflection. Documented + pinned in PR #15331 for slang#9177 (docs commit beda40e42/273bb3317); noted on the parked maintainer thread (issue comment 7873044361). Anyone touching linked-program entry-point discovery or getTargetCode behavior should know this fallback exists and is behavior someone may rely on. Related facts pinned there: public `IComponentType` has no `getEntryPointCount` (reflection `ProgramLayout` only); `Module::findEntryPointByName`/`findAndCheckEntryPoint` out-params are left UNCHANGED on failure (impl returns before writing); implicit `[numthreads]` entry-point discovery is skipped only when EVERY session target is CUDA or PyTorch.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797707335102-gettargetcode-has-an-undocumented-discover-all-ent.md`_
