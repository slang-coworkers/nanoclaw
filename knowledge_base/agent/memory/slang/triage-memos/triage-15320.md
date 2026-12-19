---
type: triage
---
# Triage: shader-slang/slang#15320 — Host C++ for a class implementing a `[COM]` interface that inherits another `[COM]` interface has an ambiguous base class (g++/clang++)
Date: 2026-12-19 | bug | high | P2 | target-emit (host C++)

## What's broken
`class Surveyor : ISurveyor` where `interface ISurveyor : IMeter` (both `[COM]`) generates host C++
(`-target executable`) in which `ComInterfaces` derives from BOTH `ISurveyor_0` and `IMeter_0`,
while the emitted `ISurveyor_0` struct already derives from `IMeter_0` → diamond → g++/clang++
"ambiguous base" error; MSVC only warns C4584. Blocks Linux/macOS for host-COM classes with
inherited interfaces (hit by #15298's Linux CI).

## Repro (VERIFIED on master b657bfa72, gcc 12.2, Linux)
The issue's repro.slang; command: `slangc repro.slang -target executable -o repro`.
Errors: `error: 'IMeter_0' is an ambiguous base of 'Surveyor_0::ComInterfaces'` plus
`-Winaccessible-base`. Captured emitted C++ (`/workspace/agent/.repro-15320/gen.cpp`):
- gen.cpp:21575 `struct ISurveyor_0 : IMeter_0`
- gen.cpp:21587 `struct ComInterfaces : public ISurveyor_0, public IMeter_0`
- gen.cpp:21593-96 getInterface cases `static_cast<ISurveyor_0*>(this)` AND `static_cast<IMeter_0*>(this)` ← the ambiguous cast.

## Codebase digest
- `emitClass` collects one `IRCOMWitnessDecoration` witness table per conformance,
  including the inherited one: source/slang/emission/slang-emit-c-like.cpp:4700-4707.
- `emitComInterfacesOfClass` writes the base list verbatim from that list (:4754-4759),
  emits per-table GUID cases with a bare `static_cast<IFace*>(this)` (:4780-4791), and
  emits virtual override declarations from ALL tables' entries (:4797-4809).
- Decorations come from `processWitnessTable`, which marks EVERY COM witness table on the
  class: source/slang/ir-passes/slang-ir-lower-com-methods.cpp:119-159.
- The sub-witness-table for the inherited conformance (C : IMeter) is legitimately built by
  IRGen: slang-lower-to-ir.cpp:11327-11365 ("construct a sub-witness-table").
- `emitComInterface` derives the interface struct's C++ bases from `IRInterfaceType`
  requirement entries whose `getRequirementVal()` is `IRWitnessTableTypeBase`
  (source/slang/emission/slang-emit-cpp.cpp:759-774) — this IS the reusable
  "direct bases of an interface" shape for any emitter-side filter.
- Tests: no existing test compiles a class implementing an inherited `[COM]` interface to a
  host target (tests/cpu-program/class-reference-counting.slang covers unrelated interfaces).

## Candidate approaches
### Approach A: inheritance-aware filtering in `emitComInterfacesOfClass` (RECOMMENDED)
- Where: slang-emit-c-like.cpp:4745-4794 (+ small helper).
- Behavior delta: before writing the base list, compute the transitive set of interfaces
  reachable as bases of another LISTED interface (via the `IRWitnessTableTypeBase`
  requirement-entry shape from emitComInterface); drop those tables from the base list.
  GUID case for a dropped interface routes through a kept interface that inherits it:
  `return static_cast<IMeter_0*>(static_cast<ISurveyor_0*>(this));` (matches the existing
  ISlangUnknown pattern at :4776-4779; two-step cast preserves COM QueryInterface identity).
- CRITICAL subtlety: keep the override-declaration loop (:4797) and any per-table emission
  over the FULL table list — the IMeter table carries `virtual read() override;` (inherited
  requirements live on the base interface's table, not flattened into ISurveyor's).
- Tradeoffs: emit-only, single file, no IR/ABI change. Risk: diamond shared-base case
  (class : IA, IB, both : ICommon) must pick one path for the ICommon GUID case — either
  resolves uniquely; kept list is never empty (a finite inheritance DAG always has a
  most-derived listed member).
### Approach B: drop inherited conformances at the producer (lower-com-methods)
- Where: slang-ir-lower-com-methods.cpp:119-159 — skip `addCOMWitnessDecoration` for
  interfaces transitively covered by another conformance.
- Ruled out: the decoration drives the override-declaration emission per table (c-like.cpp:4797)
  and the sub-witness-table is valid, complete IR referenced by the derived table's base
  linkage — dropping the decoration loses `virtual read() override;` and breaks asInterface
  paths. The IR shape is valid input; the bad state is made at C++ emission.
### Approach C: virtual inheritance for the duplicate base — ruled out: breaks COM binary
  layout / QueryInterface identity (SLANG_COM_INTERFACE expects non-virtual layout).
### Approach D: emit interface structs flat (no cross-inheritance) — ruled out: breaks every
  ISurveyor→IMeter conversion in host code and upcasts; moves the cost to all conversion sites.

## Recommended path
Mechanism: VERIFIED (not hypothesis) — `emitComInterfacesOfClass` flattens the class's COM
witness decorations into C++ base classes with no awareness that the emitted derived
interface struct already derives from the base; verified by capturing the emitted host C++
(`-target executable`, gen.cpp:21575/21587/21593-96) and the g++ error on master.
Fix: Approach A. Files: slang-emit-c-like.cpp:4745 (filter + rerouted GUID casts; keep full
list for override declarations), new test in tests/cpu-program/.
Repro: `slangc repro.slang -target executable -o repro` (repro.slang in the issue).
Acceptance: repro builds with g++ AND clang++ and prints `3`; MSVC builds without C4584;
new host-COM test with inherited interface passes; existing tests/cpu-program COM tests
(class-reference-counting etc.) unaffected.
Size: ~40-60 changed lines in one file + test → single PR, no stack.

## Sources
- Local code: slang-emit-c-like.cpp:4690-4809, slang-emit-cpp.cpp:746-826,
  slang-ir-lower-com-methods.cpp:119-159, slang-lower-to-ir.cpp:11327-11365.
- DeepWiki Q&A (COM emission flow, base list construction, GUID dispatch) 2026-12-19.
- Wiki background: inherited witness-table requirements live on nested base-interface tables
  (shared learning 1780677948078) — the load-bearing fact behind the override-loop subtlety.
- No duplicate issues (gh search "ComInterfaces ambiguous", "COM inherit": zero hits).
