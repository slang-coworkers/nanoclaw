---
type: triage
---
# Triage: shader-slang/slang#14806 — Public headers slang-com-helper.h and slang-com-ptr.h include C++ standard library headers
Date: 2026-12-01 | Category: bug (header hygiene / convention violation) | Severity: low | Priority: P3 | Component: public API headers (include/)

## What's broken
Slang public headers under `include/` should depend only on C headers, but two pull in the C++
standard library for every API consumer:
- `include/slang-com-helper.h:9,11,12` — `<algorithm>`, `<atomic>`, `<iterator>`. `<atomic>` is
  completely unused. `<algorithm>`/`<iterator>` exist only for `std::equal` + `std::size` in
  `Slang::Guid::operator==` (slang-com-helper.h:102-106, introduced by #9458, commit 831213310).
- `include/slang-com-ptr.h:6` — `<cstddef>`, used only for `std::nullptr_t` in the `ComPtr`
  constructor at slang-com-ptr.h:61-64.
Also violates the documented coding convention "use `<stdio.h>` instead of `<cstdio>`" /
"Don't use the C++ variants of C headers" (docs/design/coding-conventions.md:35-36) — `<cstddef>`
violates it as written.

## Repro (verified on top-of-tree, master d1e043f56, 2026-12-01)
```
printf '#include "slang-com-ptr.h"\nint main(){return 0;}\n' > t.cpp
g++ -std=c++17 -fsyntax-only -H -Iinclude t.cpp 2>&1 | grep -E '/(algorithm|atomic|iterator|cstddef)$'
# -> /usr/include/c++/12/{algorithm,atomic,iterator,cstddef} all pulled in
```

## Codebase digest
- `SlangUUID` (slang.h:1545-1551): `uint32_t data1; uint16_t data2; uint16_t data3; uint8_t data4[8]`
  — 16 bytes, align 4, no internal or tail padding → field-by-field `==` is byte-equivalent to the
  current `std::equal` compare.
- `slang.h` includes neither com header; pull-in chain: `slang-gfx.h:4 -> slang-com-ptr.h:4 ->
  slang-com-helper.h:7 -> slang.h`. These are the only two public headers with STL includes.
- `std::nullptr_t` is a synonym for `decltype(nullptr)` (C++ [support.cstddef]) → swapping it in the
  ctor leaves the signature, overload resolution, and ABI unchanged.
- In-tree slang code does NOT rely on the transitive STL includes (verified: every in-tree
  std::equal/std::size/std::atomic/std::nullptr_t user includes the right header itself).
- Cross-repo note (out of scope here): slang-rhi uses `std::size` without `<iterator>` at
  src/rhi.cpp:413, src/wgpu/wgpu-utils.cpp:19,22, tests/test-parallel-pipeline-creation.cpp:18,180
  (currently satisfied transitively) — needs its own include fixes.
- ABI/source-compat: no enum/vtable changes; removing includes is source-compatible for correct
  code, but downstream code that relied on the transitive includes must add them — the issue
  explicitly anticipates this. Public-header edits must stay pure ASCII (MSVC C4819), keep
  `#ifndef` include guards.

## Candidate approaches
### Approach A: field-by-field Guid compare + decltype(nullptr) (RECOMMENDED — matches issue)
- Where: slang-com-helper.h:102-106 (replace `std::equal`/`std::size` with explicit per-element
  compare of `data4`); slang-com-ptr.h:61 (`std::nullptr_t` -> `decltype(nullptr)`).
  Drop slang-com-helper.h:9,11,12 and slang-com-ptr.h:6; keep `<assert.h>` (C header).
- Behaviour delta: none. Identical compare semantics; unchanged ctor signature.
- Tradeoffs: none functional; restores C-header-only hygiene; cuts compile time for all consumers.
- Risk: low — downstream transitive-include reliance (formally a source-compat change) is the only
  exposure and the issue blesses it.

### Approach B: memcmp + ::nullptr_t
- Where: same lines; memcmp over the 16 bytes (`<string.h>`, C header); `::nullptr_t` from `<stddef.h>`.
- Behaviour delta: none today.
- Tradeoffs: memcmp correctness is conditional on SlangUUID never gaining padding (ABI-frozen, so
  safe in practice, but reasoned-correctness vs A's by-construction correctness).
- Risk: `::nullptr_t` is unreliable with clang+libstdc++ (clang's builtin stddef.h declares it
  only with MS extensions) — reporter already rejected this variant.

### Approach C: gate STL includes behind a macro / move Guid operator== out of the public header
- Behaviour delta: adds config surface; splits the definition.
- Tradeoffs: more complexity and blast radius than the problem warrants; violates one-source-of-truth.
- Risk: medium. Ruled out.

## Recommended path
Approach A. Files: include/slang-com-helper.h, include/slang-com-ptr.h only.
Repro command: see Repro above.
Acceptance criteria:
1. Same `-H` include trace on a `slang-com-ptr.h`-only TU shows NO STL headers.
2. Full build + relevant slang-test passes; Guid equality semantics unchanged.
3. Smoke TU with `ComPtr<T> p = nullptr;` compiles under g++ and clang++.
4. PR notes the downstream guidance (slang-rhi and others add missing includes themselves).
Alternative and risks: Approach B/C above.

## Sources
- Issue #14806 (skallweitNV, MEMBER; spec includes preferred + rejected alternatives).
- PR #9458 / commit 831213310 (origin of the std::equal operator==).
- docs/design/coding-conventions.md:35-36 (C-header variant rule).
- DeepWiki: helper headers are on the binary-stable surface; no upstream doc states an explicit
  STL-prohibition beyond the coding conventions; vtable/enum ABI rules don't constrain helper
  templates — this change is safe.
- Recall priors: ComPtr namespace hazards (don't rename/move anything), ASCII-only public headers,
  `#ifndef` guards, slang-com-helper.h includes slang.h.
