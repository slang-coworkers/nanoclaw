---
type: triage
---
# Triage: shader-slang/slang#15352 — Linking a host executable with gcc fails when a user static library or object file calls `slang-rt`
Date: 2026-12-20 | bug | medium | P2 | target-emit (CPU/exe downstream link) | Duplicate: no

## What's broken / being requested
With gcc as downstream C++ compiler, `slangc -target exe` fails to link when a user-supplied
static library / object file references `slang-rt` and the generated program itself does not.
Slang's link line places `-lslang-rt` before user link inputs; Ubuntu gcc passes `--as-needed`
by default, GNU ld scans left-to-right, drops the so-far-unreferenced `slang-rt`, then the
later user archive's `_slang_rt_load_dll` reference is unresolved. All three supply paths
fail: `-Xgenericcpp libuser.a`, `-Xgenericcpp user.o`, `-r ./libuser.a`.

## Repro
VERIFIED on top-of-tree (checkout c653184d2, slangc rebuilt via `cmake --build --preset release --target slangc`),
Debian gcc 12.2, GNU ld 2.40 — same error and exit 2 as reported; `-r ./libuser.a` and
`-Xgenericcpp user.o` variants fail identically. Workaround verified: `-Xgenericcpp libuser.a
-Xgenericcpp -lslang-rt` links successfully (the late pass-through `-lslang-rt` lands after
the archive), proving the position of `-lslang-rt` relative to user link inputs is the cause.
(Reporter's one-line repro crashes at runtime here because `_slang_rt_load_dll("")` segfaults
on an empty path in this env — unrelated to the link bug; direct g++ call segfaults the same.)

## Codebase digest (file:line)
- slang-rt added FIRST: source/slang/slang-code-gen.cpp:794-815 — in `compileSourceWithDownstream`,
  for CPU-host targets `libraries.add(artifact)` (:813) with `NameOnly` rep "slang-rt" (:803-811);
  skipped when pass-through is enabled.
- user `-r` libs added AFTER: slang-code-gen.cpp:1039-1040 — `libraries.addRange(linkage->m_libModules...)`
  appended to the same list; `_addLibraryReference` (slang-end-to-end-request.cpp:1751) is the
  single sink for user CPU libs/object-code libs/serialized modules. Result slice order: [slang-rt, user...].
- GCC/clang arg emission: source/compiler-core/slang-gcc-compiler-util.cpp:1179-1251 — sources (:1186),
  `-l` per library in slice order (:1207-1226), `-lstdc++ -lm` (:1228-1235), `-L`/`-F` (:1237-1244),
  user `-X` pass-through args LAST (:1246-1251). clang shares this util.
- MSVC: slang-visual-studio-compiler-util.cpp:289-340 — same [slang-rt, user] order, but link.exe
  is multi-pass so archive order is not fatal there.
- No link-order controls exist: `DownstreamCompileOptions` (slang-downstream-compiler.h:153-303)
  has no wholeArchive/as-needed flag; grep for `as-needed|whole-archive|WHOLEARCHIVE` hits only
  vendored DXC. Dead "linkOptions" block: slang-gcc-compiler-util.cpp:1160-1164.
- Related wart: `-L` paths are emitted AFTER the `-l` flags that need them (:1237 vs :1207) —
  `-L` only affects later `-l` under GNU ld's left-to-right scan.

## Candidate approaches
### Approach A: emit user pass-through args and user libs before Slang-added libs (RECOMMENDED)
- Where: slang-gcc-compiler-util.cpp:1207-1251 (move `compilerSpecificArguments` emission before
  the `-l`/`-L` block; also move `-L` block before `-l` block) + slang-code-gen.cpp:794-815 vs
  :1039-1040 (append slang-rt after `m_libModules` range, e.g. move the :794-815 block after :1040).
- Behaviour delta: link line becomes sources → user args → `-L` → `-l <user -r libs>` → `-l slang-rt`
  → `-lstdc++ -lm`. All three repro paths resolve; generated-program refs to slang-rt still resolve
  (undefined syms stay pending until ld reaches the trailing `-l`).
- Tradeoffs: gcc-style drivers accept flags in any position (compile flags, -Wl, -L anywhere),
  so relocating user args is safe; MSVC unchanged (multi-pass, order-insensitive). Fixes the
  whole class: user link input referencing ANY later-positioned Slang-added lib.
- Risk: users who relied on Slang libs appearing before their pass-through `-l` (none known;
  that order is precisely what's broken). `-I` is already intercepted into includePaths (:577).
### Approach B: wrap slang-rt with `-Wl,--no-as-needed` (or emit it unconditionally-needed)
- Where: slang-gcc-compiler-util.cpp:1207-1226, scoped via `--push-state --no-as-needed ... --pop-state`
  (ld ≥2.25) around Slang-added libs; or unscoped before `-lslang-rt`.
- Behaviour delta: linker keeps slang-rt regardless of position; one-file, ~5 lines.
- Tradeoffs: forces DT_NEEDED `libslang-rt` onto every exe even when nothing calls into it
  (regression for minimal programs on --as-needed distros, which today get the dep dropped);
  does not fix user libs referencing other user-supplied Slang-side libs; --push-state support
  must be probed (ld.bfd/ld.gold/lld all support it; older macOS drivers differ — but target is GNU-family).
- Risk: low, but paper-overs the ordering root cause (fixes the symptom per-lib).
### Approach C: document the `-X`-repeat workaround only
- Where: docs; no code change. Workaround verified working (`-Xgenericcpp libuser.a -Xgenericcpp -lslang-rt`).
- Tradeoffs: zero risk, zero fix; `-r` path workaround (`-r` after… no — `-r slang-rt` is rejected
  as "not a known linkable kind", so `-r` users have NO workaround today).
- Risk: none; leaves a supported feature broken.

## Recommended path
Mechanism: `-lslang-rt` is emitted before every user link input, and Ubuntu gcc's default
`--as-needed` makes GNU ld discard it before the later user archive is scanned
(verified by repro: repeating `-lslang-rt` as a trailing pass-through arg makes the link succeed;
upstream confirmed no link-order controls exist).
Approach A: reorder emissions so user inputs precede Slang-added libs —
(1) slang-gcc-compiler-util.cpp calcArgs: user pass-through args → `-L` → `-l` libs → std libs
(the existing dead "linkOptions" block :1160-1164 is adjacent territory);
(2) slang-code-gen.cpp: add the slang-rt artifact after the `m_libModules` range (:1039-1040) so
user `-r` libs precede it. Also fixes the latent `-L`-after-`-l` wart in the same pass.
Repro: the issue's 3-command set (all must link; exe prints `value 7`).
Accept when: all three supply paths link and run; existing tests/cpp-compiler + cpu-program suites pass;
a new test pins exe + user-archive ordering (none exists today).
Size: ~25 changed lines — single PR, no stack.
Note: `-r slang-rt` (name form) is currently rejected (`E00096 not a known linkable kind ''`),
so `-r` users have no workaround — strengthens the case for A over C.

## Sources
- Issue body (csyonghe, maintainer; reproducer + code localization).
- Local code digests (subagents): slang-code-gen.cpp:567-587/794-815/1039-1075; slang-gcc-compiler-util.cpp:1160-1251; slang-visual-studio-compiler-util.cpp:289-340; slang-downstream-compiler.h:153-303; slang-options.cpp:2673-2694.
- DeepWiki (2 Q&A): confirms no ordering/whole-archive/no-as-needed controls in DownstreamCompileOptions; user pass-through args appended last, not interleaved.
- Local repro at commit c653184d2 (reporter's exact master commit), gcc 12.2 / ld 2.40.
- Related: #15334 (LLVM exe path, where this was found); no duplicate issues (searched "slang-rt link", "as-needed", "undefined reference slang-rt").
