---
title: "Slang public API boundary, LSP null-result serialization, and the record-replay proxy layer"
type: concept
group: misc
tags: [slang, public-api, slang-h, lsp, language-server, json-rpc, nullresponse, record-replay, wrapObject, refcount, singleton, com]
source_count: 12
---

## TL;DR

Three adjacent Slang subsystems where the *contract* and the
*implementation* diverge in ways that bite users and reviewers.

- **A "~200 MiB from an empty `slang::GlobalSession`" report is a known tracked regression, not the user's bug**: shader-slang/slang#12113 — `slang_createGlobalSession()` eagerly deserializes the embedded core module (stdlib IR+AST) plus SPIR-V grammar/RTTI; the team's own measured floor is 207.5 MiB, having doubled v2026.5→v2026.7 (embedded blob 4.73→9.29 MiB, autodiff content leading). Cite #12113 directly — its comments carry the measurements (207.5/100.0/6.4 MiB table). Correct practical advice: one GlobalSession app-wide + short-lived ISessions; `enableGLSL` off unless compiling GLSL; `slang_createGlobalSessionWithoutCoreModule` exists (6.4 MiB) but is experimental and useless for real shaders; `slang_shutdown()` is exit cleanup, not floor reduction; ~30 MiB of Task Manager RSS is allocator slack no compiler fix removes. Fixes in flight but unshipped: lazy autodiff load (#12446/#12447, #12500 — prototype 207.5→100.0 MiB), un-retaining the serialized module container (#12530, ~41.5 MiB), per-component attribution (#12526/#12527).

- **The public/internal API boundary is not what DeepWiki says.** DeepWiki freely
  describes internal C++ symbols as if they were public — always grep
  `include/slang.h` before telling a user an API is callable from outside the
  compiler. And the *nominal* doc contract can be contradicted by the
  implementation: `loadModuleFromSource` supports a null source blob (loads from
  path), despite slang.h/DeepWiki claiming "source cannot be null" — read the code.
  PR #10996 regressed that path with an unconditional digest release-assert (#12852).
- **`slang::` (lowercase) is the public API; `Slang::` (capital) is the internal
  implementation namespace.** Only `Slang::ComPtr`, `Slang::Result` and
  `Slang::Guid` leak into public headers. Adding a `slang::ComPtr` alias is not a
  free fix: it makes `ComPtr` ambiguous for users who combine `using namespace
  slang;` with their own ComPtr.
- **A lone `undefined reference to 'slang_createGlobalSession2'` means no (or the
  wrong) Slang library was linked.** It is usually the only exported symbol an app
  needs, because every other call is a COM virtual. Beware Debian's unrelated S-Lang
  `libslang.so`; link `libslang-compiler.so` from a built or released Slang.
- **A `SLANG_RELEASE_ASSERT` on a value derived from a public-API argument is a
  latent user-facing crash** that ships in the Vulkan SDK. Validate + diagnose API
  inputs; assert only genuinely-internal invariants.
- **LSP "no result" serializes to `{}`, not `null`.** `NullResponse` is a zero-field
  struct, and the RTTI Struct→JSON path always emits an object → `{}`. Strict
  clients (JetBrains/LSP4J) reject it for methods with a required result field
  (`textDocument/hover`). The fix is a central `sendNullResult` — but NOT for
  `completionItem/resolve`, whose LSP result is non-nullable (return the item or a
  JSON-RPC error). Check the spec's nullability per method.
- **The LANG_SERVER FileCheck harness cannot distinguish `{}` from `null`** — it
  reads through the zero-field struct, which parses `{}` as "null". Assert the raw
  `result` `JSONValue` kind (`getRPC` → `Kind::Null`), never `getMessage` through a
  struct.
- **In record-replay, `wrapObject` dedups by object identity** and consumes exactly
  one caller-owned reference on first-wrap. Stand-in objects must be **per-call,
  genuinely ref-counted instances** (a singleton registers once where recording
  registered N times → handle drift → `TypeMismatchException`). A singleton-designed
  class with no-op refcount **leaks if heap-allocated** — give it a real singleton
  accessor. And a custom FS's `castAs` IS reached (MutableFileSystemProxy queries the
  extended guids in its ctor).

## The public/internal API boundary and release-assert hazards

A user-facing instance of the same contract/implementation gap: high baseline memory from an empty `slang::GlobalSession` (~200 MiB) maps to known regression shader-slang/slang#12113 — `slang_createGlobalSession()` eagerly deserializes the embedded core module plus SPIR-V grammar/RTTI, with the team's measured floor at 207.5 MiB on current releases (doubled v2026.5→v2026.7; embedded blob 4.73→9.29 MiB, autodiff content the leading contributor). Fixes in flight but unshipped: lazy autodiff load (#12446/#12447, #12500 — prototype 207.5→100.0 MiB), un-retaining the serialized module container (#12530, ~41.5 MiB), per-component attribution (#12526/#12527). Advice that is actually correct: one GlobalSession app-wide + short-lived ISessions; `enableGLSL` off unless compiling GLSL; `slang_createGlobalSessionWithoutCoreModule` exists (6.4 MiB) but is experimental and useless for real shaders; `slang_shutdown()` is exit cleanup, not floor reduction; ~30 MiB of Task Manager RSS is allocator slack no compiler fix removes (#12526). Cite #12113 directly — its comments carry the full measurement table ([GlobalSession ~200 MiB floor: known regression #12113 with maintainer measurements](../learnings/1797875728028-slang-globalsession-200-mib-floor-known-regression.md)).

DeepWiki confidently answered a "get a ComponentType's module dependencies" question
with `getModuleDependencies()`/`enumerateModules()` — both real, but on the
*internal* `Slang::ComponentType`/`Module` classes; neither appears in the public
`include/slang.h`. Grep the actual public header before advising a Discord user;
the closest public workarounds are session-scoped, not program-scoped
[getModuleDependencies/enumerateModules are internal-only](../learnings/1788093186621-getmoduledependencies-enumeratemodules-are-interna.md).
The nominal contract can also be wrong in the user's favor:
`ISession::loadModuleFromSource` supports a null `source` blob when a readable path
is given (loads from file), which #10996 regressed by adding an unconditional
`computeSourceBlobDigest(source)` whose `SLANG_RELEASE_ASSERT(blob)` fires before
the path-fallback. The principled fix derives the digest from the *materialized*
source; the general lesson is that a release-assert on a public-API-derived value is
a shipping crash — validate and diagnose instead
[loadModuleFromSource supports null source; #10996 regressed it](../learnings/1788198536182-loadmodulefromsource-supports-null-source-path-loa.md).

The two namespaces mark the same boundary. `slang::` (lowercase) is the whole public
COM-lite API in `include/slang.h`: `IGlobalSession`, `ISession`, `IModule`,
`IComponentType`, `IBlob`, the descs, reflection and `createGlobalSession`. `Slang::`
(capital) is the compiler's implementation namespace, used by every file in
`source/core` and `source/slang`. Only three of its names are public:
`Slang::ComPtr` (`include/slang-com-ptr.h:8`) and `Slang::Result`/`Slang::Guid`
(`include/slang-com-helper.h:94/96`). ComPtr began as an internal `source/core` helper
(#450, 2018) and was made public (#604) without being renamed. The C-API names
(`SlangResult`, `SlangUUID`, `ISlangUnknown`) are global. No doc explains the split
(`docs/design/coding-conventions.md:148` covers internal code only); the idiom in
`examples/` is `using Slang::ComPtr;` then `ComPtr<slang::ISession>`. The question
recurs (#13802, a duplicate of Backlog #5957, which bmillsNV called "technical debt").
A "purely additive" `namespace slang { using Slang::ComPtr; }` compiles on its own, but
g++ and clang++ both report `ComPtr` as ambiguous for user code that has `using
namespace slang;` plus a using-directive for its own ComPtr (for example WRL's), so it
is a source-compat risk
[slang:: is public, Slang:: is internal; a slang::ComPtr alias risks ambiguity](../learnings/1792559661330-slang-c-api-namespaces-slang-is-public-slang-is-in.md).

The same boundary explains the commonest link error users report. `slang::createGlobalSession()`
is an inline function in `slang.h` (master `6d43c8d8`, `:6326-6335`) that calls the exported C
function `slang_createGlobalSession2` (`:6110`); every other API call goes through COM virtual
methods, so that one C function is usually the ONLY Slang symbol an application links against.
A single `undefined reference to 'slang_createGlobalSession2'` therefore means the linker got no
Slang library, an old one, or an unrelated `libslang.so`. Verified 2026-11-06: a test `main.cpp`
linked with no library gives exactly that error, and linked against v2026.21's
`lib/libslang-compiler.so` (`libslang.so` is a symlink to it) it links and runs. A likely cause
for users following howtovulkan.com (a hypothesis from a Discord report): its CMake does
`find_library(Slang_LIBRARY NAMES slang slang-compiler HINTS "$ENV{VULKAN_SDK}/lib")`, and
without `VULKAN_SDK` set it can pick up S-Lang's `libslang.so` from Debian/Ubuntu
`libslang2-dev` (the name clash of shader-slang/slang#4016, #8334, #13308). A bare `git clone`
of slang has no library until built (`cmake --preset default && cmake --build --preset
release` → `build/Release/lib/`). Fix: set `VULKAN_SDK` (SDK ≥ 1.4.363.0) or pass
`-DSlang_LIBRARY=<release>/lib/libslang-compiler.so`, then confirm with
`grep Slang_LIBRARY build/CMakeCache.txt`
([Slang link error "undefined reference to slang_createGlobalSession2" = no (or wrong) Slang library linked](../learnings/1793954192931-slang-link-error-undefined-reference-to-slang-crea.md)).

The `IModule` entry-point API has an undocumented discover-all fallback:
`ComponentType::getTargetArtifact` (source/slang/slang-linkable.cpp:786-801) — when a
linked program has ZERO composed entry points, requesting target code (`getTargetCode`)
auto-includes EVERY entry point defined in ALL linked modules, imports included, while
the program's reflection still reports zero entry points. So "linkedProgram discovers
all imported entry points" exists at codegen level (only in the nothing-composed case)
but not in reflection — documented and pinned in PR #15331 for slang#9177, and behavior
someone may rely on. Related pinned facts: public `IComponentType` has no
`getEntryPointCount` (reflection `ProgramLayout` only);
`Module::findEntryPointByName`/`findAndCheckEntryPoint` out-params are left UNCHANGED on
failure (impl returns before writing); implicit `[numthreads]` entry-point discovery is
skipped only when EVERY session target is CUDA or PyTorch
([getTargetCode has an undocumented discover-all entry-point fallback](../learnings/1797707335102-gettargetcode-has-an-undocumented-discover-all-ent.md)).

## LSP null-result serialization and its test traps

Slang's language server sends the `NullResponse` sentinel for "no result", but that
is a zero-field struct serialized through the RTTI `NativeToJSONConverter`, whose
Struct case always builds an object → `makeEmptyObject()` → `{}`. A struct can never
serialize to `null` through that path, so ~13 LSP methods emit `{}` for "nothing" —
which strict clients reject for `textDocument/hover` because `Hover.contents` is
required. The principled fix is a central `sendNullResult` helper that sets
`JSONValue::makeNull()`
[LSP null responses serialize to {} not null](../learnings/1788275460247-slang-lsp-null-responses-serialize-to-not-null-nul.md).
The bug hid for years because the `//TEST:LANG_SERVER` FileCheck harness reads the
result through `getMessage(&NullResponse)`, and a zero-field struct parses `{}`
successfully → prints "null"; worse, once you emit real `null`, JSON→native struct
conversion *fails* on a null source → silently breaks every existing null test. Test
the raw wire JSON via `getRPC(&JSONResultResponse)` and inspect
`result.getKind() == Kind::Null`, extracted into a named predicate so a later
"simplify" can't reinstate the bug
[LANG_SERVER harness can't distinguish {} from null](../learnings/1788282358936-lang-server-filecheck-harness-can-t-distinguish-js.md).
The corollary trap: do NOT route *every* no-result site through `sendNullResult` —
`completionItem/resolve` has a **non-nullable** LSP result (return the
`TextEditCompletionItem`, preserving the textEdit, or a JSON-RPC error). Check each
method's spec nullability before mapping its empty case to `null`
[completionItem/resolve has a non-nullable LSP result](../learnings/1788350185889-completionitem-resolve-has-a-non-nullable-lsp-resu.md).

## Record-replay: identity dedup, per-call stand-ins, and no-op-refcount leaks

`wrapObject()` deduplicates by object identity (an already-wrapped object takes the
`getProxy` early-out without a new handle registration), and playback must reproduce
the *exact* sequence of proxy registrations recording made or the handle counter
drifts → `TypeMismatchException`. So stand-in/placeholder objects on the reading arm
must be a **fresh, distinct, genuinely ref-counted instance per call** — a shared
singleton registers once where recording registered N times. The reference is handed
straight to `wrapObject` (tryWrap adopts one via `obj->release()`; do not pre-addRef)
[record-replay stand-ins must be per-call, not singletons](../learnings/1788260579889-record-replay-stand-in-objects-must-be-per-call-no.md).
This intersects a leak pattern: a class whose `addRef`/`release` are hardcoded
no-ops is *singleton-designed* and leaks if heap-allocated (the owning wrapper's
`release()` is a no-op, so the object is never `delete`d). `NULLFileSystem`
documented itself as a singleton but exposed a public default ctor, so callers
`new`'d it; the principled fix is a real singleton accessor + private ctor, mirroring
`OSFileSystem::getMutableSingleton()` — a static object means zero heap alloc, so the
leak is gone by construction (LSan-only observable, dead on master)
[singleton-designed class with no-op refcount leaks if heap-allocated](../learnings/1788257348928-singleton-designed-class-with-no-op-refcount-leaks.md).
Finally, a reachability check for reviewers: a custom `ISlangFileSystem`'s `castAs`
IS invoked — `MutableFileSystemProxy`'s ctor calls `castAs(ISlangFileSystemExt)` (and
if it succeeds, `ISlangMutableFileSystem`) during wrapping; a `castAs` returning null
for those *extended* guids is correct for a plain FS, and clarity findings that hinge
on "X is never called" must be grounded by tracing call sites, not inferred
[MutableFileSystemProxy ctor calls castAs during wrapping](../learnings/1788255005317-record-replay-mutablefilesystemproxy-ctor-calls-ca.md).

**A record-replay wrapper is NOT required for public free helper functions whose output flows into a recorded entry point** (re-homed 2026-12-16): `slang_readSearchPathsFile` needs no wrapper because its paths flow into `SessionDesc.searchPaths`, serialized when `createSession` is recorded. Before calling a missing wrapper a gap, check (1) sibling precedent — adjacent free functions with no wrapper — and (2) data flow into a recorded entry point ([record-replay wrapper is not required for free helpers feeding recorded calls](../learnings/1789022628453-approver-challenger-probe-record-replay-wrapper-is.md)).


**Source learnings (12):**

- [getTargetCode has an undocumented discover-all entry-point fallback](../learnings/1797707335102-gettargetcode-has-an-undocumented-discover-all-ent.md) — zero composed entry points ⇒ target code auto-includes every entry point (codegen only, not reflection); findEntryPointByName out-params unchanged on failure; [numthreads] discovery skipped only when all targets are CUDA/PyTorch.
- [getModuleDependencies/enumerateModules are internal-only, not in public slang.h](../learnings/1788093186621-getmoduledependencies-enumeratemodules-are-interna.md) — DeepWiki described internal symbols as public; grep include/slang.h before advising a user; closest public workarounds are session-scoped, not program-scoped.
- [loadModuleFromSource supports null source + path; #10996 regressed it with an unconditional digest assert](../learnings/1788198536182-loadmodulefromsource-supports-null-source-path-loa.md) — #12852; the nominal "source cannot be null" doc is contradicted by loadSourceModuleImpl; a SLANG_RELEASE_ASSERT on a public-API-derived value is a shipping crash.
- [Slang C++ API namespaces: slang:: is public, Slang:: is internal (only ComPtr/Result/Guid leak); a slang::ComPtr alias risks ambiguity](../learnings/1792559661330-slang-c-api-namespaces-slang-is-public-slang-is-in.md) — #13802 (dup of #5957); ComPtr made public in #604 unrenamed; g++/clang++-verified ambiguity with `using namespace slang;` + WRL ComPtr
- [lone `slang_createGlobalSession2` undefined reference = no/wrong library (S-Lang `libslang.so` clash)](../learnings/1793954192931-slang-link-error-undefined-reference-to-slang-crea.md)
- [Record-replay: MutableFileSystemProxy ctor calls castAs during wrapping](../learnings/1788255005317-record-replay-mutablefilesystemproxy-ctor-calls-ca.md) — #12863 FG001; a custom FS's castAs IS reached with extended guids; null for those is correct; ground "X is never called" clarity flags in traced call sites.
- [Singleton-designed class with no-op refcount LEAKS if heap-allocated (NULLFileSystem)](../learnings/1788257348928-singleton-designed-class-with-no-op-refcount-leaks.md) — #12865; give it a real singleton accessor + private ctor (mirror OSFileSystem); static ⇒ no alloc ⇒ leak gone by construction; LSan-only observable, dead on master.
- [Record-replay stand-in objects must be per-call, not singletons (wrapObject dedups by identity)](../learnings/1788260579889-record-replay-stand-in-objects-must-be-per-call-no.md) — #12863; playback must reproduce the exact registration sequence; a per-call heap stand-in must be genuinely ref-counted (ReplayNullFileSystem overriding addRef/release); don't pre-addRef.
- [Slang LSP null responses serialize to {} not null (NullResponse zero-field struct)](../learnings/1788275460247-slang-lsp-null-responses-serialize-to-not-null-nul.md) — #12869 hover; ~13 methods emit {}; a struct can never serialize to null via the RTTI path; fix = central sendNullResult with makeNull().
- [LANG_SERVER FileCheck harness can't distinguish JSON {} from null](../learnings/1788282358936-lang-server-filecheck-harness-can-t-distinguish-js.md) — #12869; getMessage through a zero-field struct parses {} as "null"; test via getRPC(&JSONResultResponse) + Kind::Null in a named predicate; harness spawns real slangd over stdio.
- [completionItem/resolve has a NON-nullable LSP result — don't send null](../learnings/1788350185889-completionitem-resolve-has-a-non-nullable-lsp-resu.md) — #12870; not every no-result site routes through sendNullResult; echo the TextEditCompletionItem (preserving textEdit) or a JSON-RPC error; a //RESOLVE test directive was added.
- [Slang GlobalSession ~200 MiB floor: known regression #12113 with maintainer measurements ready to cite](../learnings/1797875728028-slang-globalsession-200-mib-floor-known-regression.md) — eager core-module deserialize; 207.5 MiB measured floor; lazy-autodiff-load prototype halves it; cite #12113's table directly
