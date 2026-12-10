---
type: triage
---

# Triage: shader-slang/slang#14963 — Generic structs implementing IDifferentiableFunc fail interface conformance E38105

Date: 2026-12-09 | bug | high | P2 | frontend (conformance checking + autodiff witness synthesis)

## What's broken

A **generic** struct conforming to `IDifferentiableFunc<float, float2>` with a `[Differentiable] operator()`
fails semantic checking with 6× E38105 "interface requirement mismatch" on the synthesized derivative members
`fwd_diff`, `apply_bwd`, `remat` (one triple per `[Differentiable] operator()` requirement — the interface has
two: `IDifferentiableMutatingFunc` at core.meta.slang:2138 and `IDifferentiableFunc` at :2148). The identical
**non-generic** struct compiles. Extension-declared conformance fails identically. No workaround within the
generic form.

## Repro

Confirmed on master HEAD c75a21cf3 (slangc rebuilt 2026-12-09, Release). Decl-check-time failure — no GPU needed.

```
./build/Release/bin/slangc repro.slang -target spirv -entry computeMain -stage compute -o repro.spv
```

repro.slang = the issue's exact shader (also at /workspace/agent/scratch/repro-14963.slang; non-generic
control at /workspace/agent/scratch/repro-14963-nongeneric.slang passes).

**Empirical trigger matrix** (subagent-tested variants in /workspace/agent/scratch/repro14963/ and
/workspace/agent/scratch-14963/): the failure needs BOTH a generic conforming type AND a `[Differentiable]`
interface method whose signature mentions the **type pack** (`each TP`). generic+non-pack OK; non-generic+pack
OK; generic+pack FAIL.

## Codebase digest (file:line, all slang-check-decl.cpp unless noted)

- Interface: `IDifferentiableFunc<TR, each TP>` core.meta.slang:2144; reqs `fwd_diff` core:771
  (`__associatedfunc FwdDiffFuncType<FType>`), `apply_bwd`/`remat` core:795/798.
- `[Differentiable]` interface requirement → sibling `FuncConstraintDecl` reqs
  `This.op : IForward/IBackwardDifferentiable<This.op>`: `synthesizeDifferentiabilityRequirements` 16678,
  requirement branch 17022–17076; `constraintDecl->loc = decl->loc` 17038 → explains error locs 2138/2148.
- Non-interface path: module-scope synthesized extension over func-as-type via `extendContainerDecl` 9804;
  `liftDeclFromGenericContainers` 7326 **clones** the GenericDecl (T → distinct T′); members added by
  `addSynthesizedFunc` 16293, typed by `getCalculatedDiffFuncType` → `getSpecializedBuiltinType("FwdDiffFuncType"/...)`
  (slang-check-impl.h:3398-3457).
- Conformance: `checkInterfaceConformance` 12139 → `findWitnessForInterfaceRequirement` 11019 →
  FuncConstraintDecl branch 11098–11211 (`isSubtype` 11144) → `doesMemberSatisfyRequirement` 7161 →
  SynthesizedFuncDecl branch 7216 → `doesSignatureMatchRequirement` 6078 → **canonical funcType equality 6116**;
  E38105 emitted at **11438** (no DifferentiabilityMismatch note ⇒ not 11427).
- Wrapper path clue: `$__syn_` wrapper inherits requirement's nameAndLoc
  (`synthesizeMethodSignatureForRequirementWitnessInner` 8178) and `[Differentiable]` attrs
  (`addModifiersToSynthesizedDecl` 7966–7992) → derivative synthesis re-runs on the wrapper.
- Existing coverage: only non-generic `tests/language-feature/ifunc/diff-functor.slang`; no generic test.

## Candidate approaches

### Approach A: Fix the producer — make the synthesized members' func type canonical-equal to the requirement's (RECOMMENDED)
- Where: `synthesizeDifferentiabilityRequirements` 16678–17016, `extendContainerDecl` 9804,
  `liftDeclFromGenericContainers` 7326/7397–7464, `applyExtensionToType` 19128, suspect
  `createDefaultSubstitutionsIfNeeded` on the wrapper's stale parent chain 16733–16739.
- Behaviour delta: the `FwdDiffFuncType`/`ApplyForBwdFuncType`/`RematFuncType` computed on the func-as-type
  (lookup form `This.op`, This := GenericStruct<T>, pack TP := float2) is built in the same substitution
  environment as the requirement side, so the 6116 canonical equality holds.
- Tradeoffs: root-cause fix per repo methodology; needs a debugger trace of which side of the 6116 equality
  diverges (dump both canonical types) — cloned-T′ vs original-T, or pack expansion shape.
- Risk: moderate blast radius (all synthesized derivative conformances); well covered by existing autodiff tests.

### Approach B: Fix the comparison — canonicalize both sides through the conformance substitution at 6078–6116
- Where: `doesSignatureMatchRequirement` 6078–6116, `doesMemberSatisfyRequirement` 7161–7216.
- Tradeoffs: consumer-side patch; repo methodology warns this can mask a representation bug. Only correct if
  the two forms are legitimately equal-but-differently-spelled (pack vs expanded). Not recommended as primary.

### Approach C: Port the #10911 pattern
- PR #10911 fixed requirement-synthesized methods under generics (witness params); inspect its diff and apply
  the same treatment to the autodiff FuncConstraintDecl/wrapper path. Not a distinct fix — a reference for A.

## Recommended path

**Approach A.** First step for the fixer: reproduce, then dump the two canonical func types compared at
slang-check-decl.cpp:6116 for the failing `fwd_diff` witness and pin the divergence (hypothesis: the synthesized
member's type references the lifted/cloned generic param T′ or an unexpanded pack, while the requirement side
references the struct's original T with TP substituted). Fix the construction site so both sides share one
substitution environment. Use PR #10911's diff as the pattern reference.

**Repro:** `./build/Release/bin/slangc repro.slang -target spirv -entry computeMain -stage compute -o repro.spv`
(issue's shader; fails today with 6× E38105).

**Accept when:** issue repro + generic+pack variants compile clean; non-generic control and
tests/language-feature/ifunc/diff-functor.slang still pass; new regression test (generic struct :
IDifferentiableFunc) added under tests/language-feature/ifunc/.

## Sources

- DeepWiki: confirms clone-and-substitute design of `liftDeclFromGenericContainers` (cloned binders differ by
  identity; relationship expressed via substitutions) and that generic signature conformance compares
  specialized constraint types with `equals` — consistent with the 6116-equality failure hypothesis.
- Related issues: #10900 (closed; fixed by PR #10911 — requirement-synthesized methods under generics, prime
  reference), #13508 (open; E38105 from `throws` on primal — different trigger), #14232 (open; E30604 generic
  autodiff nesting), #14920 (open; value-generic [Differentiable] crash — same neighborhood), #13301 (closed by
  #13742). No exact duplicate.
