---
type: triage
title: "Triage #15319 — SPIR-V debug info stack overflow on recursive struct via array-of-pointers / ptr-to-ptr"
---
# Triage: shader-slang/slang#15319 — SPIR-V debug info (-g2+): stack overflow on a struct that reaches itself through an array of pointers or a pointer to a pointer
Date: 2026-12-18 | bug | medium | P2 | target-emit (SPIR-V) | Duplicate: no

## What's broken
`slangc -target spirv -g2` (or -g3) SIGSEGVs with no diagnostic when a module contains a
struct that reaches itself through a *nested* indirection: `Node* children[2]` (array of
pointers) or `Node** children` (pointer to pointer). Direct pointer fields (`Node* left`)
compile fine. Same shapes compile at -g0/-g1 (no debug info). Via the API,
`SLANG_DEBUG_INFO_LEVEL_STANDARD/MAXIMAL` kills the host process.

## Repro (verified on master b657bfa72, fresh `cmake --build --preset release --target slangc`)
`struct Node { Node* children[2]; float value; }; [[vk::push_constant]] Node* root;`
+ trivial compute main. Command: `slangc repro.slang -target spirv -entry main -g2 -o out.spv`
Results (Linux x64, L40S host):
- `Node* children[2]` -g2 → exit 139 SIGSEGV ✅; -g0 → ok
- `Node** children` -g2 → exit 139 SIGSEGV ✅; -g0 → ok
- `Node* left; Node* right` -g2 → ok ✅
- Stack-size sweep 8MB→256MB: crashes at *every* size ⇒ unbounded (infinite) recursion,
  not deep-but-finite. Reporter's macOS backtrace confirms alternating
  `emitDebugTypeImpl` ↔ `emitDebugType` frames.
Repro files: /workspace/agent/scratch/15319/{repro,repro-ptrptr,repro-plain}.slang

## Codebase digest (source/slang/emission/slang-emit-spirv.cpp, master b657bfa72)
- `emitDebugType` :11617-11631 — checks cache `m_mapTypeToDebugType` at :11621 *before*
  emitting; result cached at :11629 **only after `emitDebugTypeImpl` returns**. Adds the
  struct to `m_emittingTypes` at :11625 before descending, removes at :11628 — but nothing
  on the struct path ever *consults* `m_emittingTypes` to break a cycle.
- Struct-field loop in `emitDebugTypeImpl` :11349-11391 — the only recursion guard
  (:11364-11386): fires only when the field itself is a bare one-level `IRPtrTypeBase`
  whose `getValueType()` is directly an `IRStructType` that is in `m_emittingTypes`;
  then emits `emitDebugForwardRefs` (:11677, cached in `m_mapForwardRefsToDebugType`)
  wrapped in a `DebugTypePointer` (:11377). Otherwise :11390 `emitDebugType(fieldType)`.
- Array branch :11456-11469 — `emitDebugType(elementType)` at :11464, no in-flight check.
- Pointer branch :11559-11576 — `emitDebugType(baseType)` at :11563, no in-flight check.
- History: guard added in #4527 (ce4ffc342), reworked in #5319 (2ee898109); unchanged since.
- Tests: only direct-pointer recursion covered — `tests/spirv/debug-type-pointer.slang`
  (`LinkedNode* pNext`, -g2, asserts ForwardRefs) + `debug-type-pointer-2.slang`. No test
  exercises `Node*[]` or `Node**` fields.
- Cross-check (DeepWiki): the DWARF/LLVM debug path solves the same cycle by installing a
  forward-declared placeholder in the cache *before* descending into fields; the SPIR-V
  path writes its cache entry only after emission completes.

## Mechanism (verified by repro + code trace)
`Node* children[2]` → field is `IRArrayType(Ptr(Node))`, fails `as<IRPtrTypeBase>` at
:11364 → :11390 `emitDebugType(ArrayType)` → array branch :11464 →
`emitDebugType(Ptr(Node))` → pointer branch :11563 → `emitDebugType(Node)`: cache miss
(cached only at :11629 after completion), Node ∈ `m_emittingTypes` but never consulted →
`emitDebugTypeImpl(Node)` again → same field loop → infinite cycle, SIGSEGV.
`Node**`: field passes :11364 but `fieldPtrBaseType = PtrType(Node)` fails
`as<IRStructType>` at :11367 → same unguarded path. `Node* left`: passes both checks →
forward ref → terminates. The guard recognizes exactly one wrapper shape and the
in-flight set exists but is dead on every other path.

## Candidate approaches
### Approach A: extend the field-level guard to peel wrappers (surgical, enumerative)
- Where: slang-emit-spirv.cpp:11364-11386
- Peel arrays/multi-level pointers off the field type to find an in-flight struct, emit
  the forward ref, then re-wrap it in DebugTypeArray/DebugTypePointer to rebuild the field
  debug type (array(pointer(forwardRef))).
- Tradeoffs: duplicates emit logic of :11456/:11559 at the field site; every wrapper kind
  (array, ptr, ptr-to-ptr, combinations, future wrappers) needs its own case — the input
  class is "any wrapper chain over a pointer to the in-flight struct", which enumeration
  cannot close.
- Risk: combinatorial shape lists; next wrapper shape (e.g. `Node** children[4]`) reopens
  the bug.
### Approach B (recommended): cycle check at the single entry point `emitDebugType`
- Where: slang-emit-spirv.cpp:11617-11631 (and delete the now-redundant field special case
  :11362-11386, or leave it — output identical)
- In `emitDebugType`, after the cache miss at :11621: `if (type is IRStructType &&
  m_emittingTypes.contains(type)) return emitDebugForwardRefs(type);` — i.e. any re-entry
  with a struct currently being emitted gets its cached forward ref instead of recursing.
  Mirrors the DWARF path's placeholder-before-descent pattern (DeepWiki) and reuses the
  existing `emitDebugForwardRefs` cache (:11677).
- Behaviour delta: terminates recursion for *every* wrapper chain (array, ptr-to-ptr,
  mixed, future); non-recursive types unaffected (set is only populated mid-emission);
  direct-pointer fields produce the identical emitted sequence (pointer branch :11568 wraps
  the forward ref exactly as the old guard did at :11377), so
  tests/spirv/debug-type-pointer.slang output is unchanged.
- Tradeoffs: the forward ref resolves via the outer in-flight emission — same resolution
  path the existing guard already relies on; `emitDebugForwardRefs` asserts on non-struct
  so the check must be struct-gated.
- Risk: low — guard fires only on genuine re-entry (in-flight membership), ~5 added lines;
  deleting the field-level special case is the only judgement call (keep one source of
  truth per repo convention, but optional in first PR).
### Approach C: depth cap in emitDebugType (rejected)
- Returns fallback type past a depth limit. Masks the cycle, silently emits incomplete
  debug info, and always fires (recursion is infinite). Symptom-level fix; rejected.

## Recommended path
Approach B. Mechanism verified by repro (SIGSEGV at every stack size on -g2, ok at -g0 and
for direct-pointer fields) + code trace above.
- Files: source/slang/emission/slang-emit-spirv.cpp:11617-11631 (+ optional removal of
  :11362-11386); test: new tests/spirv/ debug-type-pointer test with `Node* children[2]`
  and `Node** children` fields at -g2 (assert compile + ForwardRefs presence).
- Acceptance: both repro shapes compile at -g2/-g3 without crash; SPIR-V passes
  SLANG_RUN_SPIRV_VALIDATION=1; existing debug-type-pointer tests unchanged; new
  regression test in tests/spirv/.
- Size: ~10-20 changed lines + test ⇒ single PR, no stack.

## Sources
- Local checkout master b657bfa72 (line numbers verified by direct read 2026-12-18).
- Reporter's macOS 26 crash report (alternating emitDebugTypeImpl/emitDebugType frames).
- DeepWiki Q&A: DWARF debug path placeholder pattern; SPIR-V NonSemantic forward-ref
  availability (OpExtInstWithForwardRefsKHR).
- Related but distinct: #13404 (reporter says different cause); #8992 closed, unrelated.
- Shared learning: SPIR-V debug-info emitDebugTypeImpl is the area where "the emitter is
  the producer" — fix belongs in the emitter (wiki: slang-backends-spirv-debug-info-emission).
