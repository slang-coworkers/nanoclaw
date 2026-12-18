---
type: triage
---
# Triage: shader-slang/slang#15284 — Publish reference documentation pages for the slang.* standard modules
Date: 2026-12-17 | feature-request (docs infrastructure) | severity: low | priority: P2 | component: docs (docgen; crosses CLI/frontend tooling)

## What's broken / being requested
The public Standard Modules Reference (docs.shader-slang.org/.../core-module-reference/, content of
shader-slang/stdlib-reference) documents only the core module. The 7 standard modules
(slang.neural, slang.numerics, slang.numerics.differentiable, slang.functional, slang.collections,
slang.raytracing.portable, experimental.workgraph) ship with `///` doc comments but have no public
reference pages. Issue asks: docgen for standard modules + per-module layout in stdlib-reference +
publishing flow update + per-module content pass (`@internal` / `// @hidden:`).

## Mechanism (verified by reading source + tracing pipeline)
The doc pipeline is reachable ONLY through core-module compilation:
- `-doc` sets `CompileCoreModuleFlag::WriteDocumentation` — `source/slang/slang-options.cpp:1349`
  (option table) and the flag-mapping at `slang-options.cpp:3647-3654`.
- `-compile-core-module` → `Session::compileCoreModule` → `compileBuiltinModule(Core, flags)`
  (`source/slang/slang-global-session.cpp:384-387`); the flag check at :454-468 reads CWD
  `config.txt` and calls `writeCoreModuleDoc(configText)`.
- `Session::writeCoreModuleDoc` (`slang-global-session.cpp:311-339`) loops ONLY `coreModules`
  (populated solely by embedded builtin compilation, :451): extracts `ASTMarkup` from each
  `ModuleDecl`, runs `DocMarkdownWriter`, writes CWD-relative `toc.html` + `summary.txt` + pages.
- Standard modules never pass through this path: slang-bootstrap compiles their `.slang` sources at
  BUILD time into `.slang-module` blobs (`source/standard-modules/CMakeLists.txt:100-116`,
  per-module CMakeLists, e.g. neural/CMakeLists.txt:24,44-66); at runtime `import slang.neural`
  loads them via `loadModuleImpl(..., ModuleBlobType::IR, ...)` — serialized IR/AST, not a
  doc-extractable source compile (`source/slang/slang-session.cpp:69-139, 2069-2117`).
So: no code path extracts markup from a standard module's ModuleDecl. `DocMarkdownWriter` and
`ASTMarkupUtil::extract` are already module-agnostic (DeepWiki confirmed; writer's fixed page tree
index/interfaces/types/attributes/global-decls at slang-doc-markdown-writer.cpp:2772-2798 is the
only layout hardcoding). Visibility filtering (`// @hidden:` / `@private:` / `@internal:` /
`@public:` region markers → `MarkupVisibility`, dropped unless Public) already exists:
source/compiler-core/slang-doc-extractor.cpp:723-786, enum slang-doc-extractor.h:12,
filter slang-doc-markdown-writer.cpp:2629-2674.

## Repro / verification of the gap
Clone shader-slang/stdlib-reference; run `slangc -compile-core-module -doc` inside it (this is what
docs/build_reference.ps1:43 does) → only core-module pages (types/, interfaces/, attributes/,
global-decls/) are produced; nothing for slang.neural & co. (No runtime bug; capability gap.)

## Candidate approaches
### Approach A: per-module slangc invocation, CWD-based config reused (recommended)
- Where: new CLI option (e.g. `-compile-module-doc <name>` or extend `-doc` to take a module name)
  in `source/slang/slang-options.cpp`; generalize `writeCoreModuleDoc(String)` →
  `writeModuleDoc(Module*, String)` at slang-global-session.cpp:311; new path that compiles a
  standard module's `.slang` source with the front end (mirroring slang-bootstrap's flags:
  -load-core-module / -experimental-feature) to obtain its `ModuleDecl`+`SourceManager`, then runs
  the existing extract+write.
- Behaviour delta: publisher (build_reference.ps1) cds into a per-module dir of stdlib-reference
  (each holding its own config.txt) and invokes slangc per module; pages land under `<module>/`
  naturally because all writes are CWD-relative. Core module keeps the root config.txt → existing
  URLs (shader-slang.org/stdlib-reference/types/...) unchanged.
- Tradeoffs: smallest compiler diff; compiler stays layout-agnostic (CWD convention unchanged);
  per-module configs mirror the existing core config.txt format exactly.
- Risk: compiling each module source must replicate slang-bootstrap's exact flags (experimental
  features, core-module archive) — drift would make doc pages differ from shipped modules;
  intra-module imports (e.g. raytracing portable's `import slang.raytracing.portable`) need the
  loaded-module context resolved from source instead.
### Approach B: one-shot `-compile-stdlib-docs` command (compiler iterates all modules)
- Where: same files as A plus config/toc discovery per module inside slangc.
- Behaviour delta: single command generates everything; build_reference.ps1 shrinks to one call.
- Tradeoffs: compiler learns about multi-module layout + config discovery (coupling); larger diff;
  per-module config location becomes a compiler convention.
- Risk: medium — more surface to get wrong; still needs the same module-source-compile path as A.
### Approach C: standalone doc tool (like slang-bootstrap) using front-end API
- Where: new tool target linking source/slang internals; calls ASTMarkupUtil::extract +
  DocMarkdownWriter directly.
- Tradeoffs: no public CLI surface change, but duplicates A's session plumbing and adds a binary;
  DocMarkdownWriter is internal (source/slang), so the tool must live in-tree regardless.
- Risk: maintenance of a near-duplicate entry point. Ruled out: A reaches the same internals with
  less packaging.

## Recommended path
Approach A. Mechanism (verified by source read of slang-global-session.cpp:311-339/:454-468 and
slang-options.cpp:1349/:3647-3654, plus DeepWiki Q&A 2026-12-17): the gap is produced at the CLI
wiring layer — only core-module compilation can carry WriteDocumentation; fix there by letting a
named standard module's source compile carry it too.
Stack (compiler+publishing >100 lines total, cross-repo):
1. Compiler PR (~150-200 lines): `-doc`/new option takes a module name; writeModuleDoc
   generalization; standard-module source-compile path for doc extraction; per-module smoke test
   (compile each module's doc; assert non-empty page set for one module, e.g. functional).
2. Publishing PR (~100 lines, slang repo): docs/build_reference.ps1 loops modules;
   docs/stdlib-docgen.md rewrite for per-module flow; release.yml step unchanged in essence
   (.github/workflows/release.yml:447-462 — bot may not push .github/**; sketch to humans).
3. stdlib-reference repo (separate repo, content): per-module dirs + config.txt each, hand-written
   top-level index.md listing modules (root index.md is already hand-written — not generated);
   per-module `@internal`/`@hidden` content passes, incremental per module.
Acceptance criteria: (1) all 7 modules get public reference pages with the same
Interfaces/Types/Attributes/Global Declarations structure; (2) existing core-module URLs keep
working (no path changes for core pages); (3) regenerated site builds in Jekyll; (4) internal
helpers (__builtin* numerics etc.) absent from public pages; (5) build_reference.ps1 regenerates
all modules in one run.
Alternative note: #6770 (rename stdlib-reference → core-module-reference) points the opposite way;
if #15284 lands, that rename becomes moot — worth a maintainer word.

## Sources
- Local source: slang-global-session.cpp:311-339, :454-468, :389-445; slang-options.cpp:1349, :3647-3654, :4849-4852; slang-doc-ast.cpp:94-156; slang-doc-extractor.cpp:723-786; slang-doc-markdown-writer.cpp:2629-2674, :2676-2723, :2751-2820; slang-session.cpp:27-139, 2069-2117; standard-modules/CMakeLists.txt:100-116.
- docs/build_reference.ps1:16-49; docs/stdlib-docgen.md:22-31, :108-116; .github/workflows/release.yml:447-462.
- stdlib-reference repo layout (gh api): root config.txt (@title/@libname/@rootdir/@includedecl), hand-written index.md, _includes/stdlib-reference-toc.html, types/ (260 page dirs), interfaces/, attributes/, global-decls/.
- DeepWiki (2026-12-17): pipeline is module-aware in AST/markup machinery, CLI+layout core-specific; loop over coreModules would overwrite outputs; standard modules load as serialized IR, source-compile is the doc-extractable path.
- Related issues: #6770 (rename repo — opposite direction), #6771 (deprecated-in-docs), #8721 (Texture docs).
- Shared wiki: MarkupVisibility pipeline learning (/workspace/shared/wiki/learnings/1780918035054-...md) — `//@hidden:` handling confirmed.
