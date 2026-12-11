---
type: triage
title: "Triage: shader-slang/slang#14987 — per-member passing-mode decorations (DifferentialPair)"
description: Feature request for a `passing_mode` declaration assigning in/out/inout per struct member, used as `as:<mode>` on a parameter; motivated by autodiff DifferentialPair ergonomics.
tags: [autodiff, language-semantics, feature-request, design]
---

# Triage: shader-slang/slang#14987 — per-member passing-mode decorations (motivated by DifferentialPair)
Date: 2026-12-10 | Category: feature-request | Severity: low | Priority: P3 | Component: frontend / autodiff (language semantics)

## What's being requested
A `passing_mode` declaration that gives a struct type a named mode assigning a passing mode
(`in`/`out`/`inout`) to each member; a parameter opts in with `as:<mode>`. Motivation:
`DifferentialPair<T>` in a backward derivative must today be `inout` wholesale even though the
primal `p` is read-only input and the differential `d` is write-only output — forcing the
`x = diffPair(x.p, ...)` round-trip and a lying signature. Author: jhelferty-nv (MEMBER), part of
his parameter-passing-mode design arc (#13831 Split QualType into ExprInfo, #13832 Restrict
entry-point passing modes, #14105 Consolidate mode-modifier validation).

## Repro
N/A — language design proposal, no defect. Illustrative examples are in the issue body.

## Codebase digest (file:line pointers)
- Passing mode is a WHOLE-PARAMETER type-level wrapper at every layer; no per-member hook exists:
  - AST: `ParamPassingMode` enum `source/slang/ast/slang-ast-support-types.h:1853`; modifiers parsed
    `slang-parser.cpp:11524`; wrapper types `OutParamType`/`BorrowInOutParamType`/... 
    `slang-ast-type.h:957-1027`; built by `getParamTypeWithModeWrapper` `slang-check-shader.cpp:3117-3150`.
  - Call-site legality: invoke-expr loop `slang-check-expr.cpp:4495-4620` (l-value requirement,
    `OutImplicitCastExpr`/`InOutImplicitCastExpr` temp+writeback); aliasing check :4349-4416.
  - IR: `IROutParamType`/`IRBorrowInOutParamType` wrap the whole value type `slang-ir-insts.lua:423-431`;
    `splitParameterDirectionAndType`/`fromDirectionAndType` `slang-ir-util.h:84-122`; whole-argument
    lowering `addArg` `slang-lower-to-ir.cpp:3564-3751`. ~15 passes pattern-match top-level
    `as<IROutParamTypeBase>` — none recurse into members.
- Autodiff synthesizes "in → inout DifferentialPair" at THREE mirrored sites:
  `BwdDiffFuncType::_resolveImplOverride` `slang-ast-type.cpp:785-946` (In→BorrowInOut pair :866-868);
  checker mirror `getBackwardDiffFuncType` `slang-check-expr.cpp:6060-6200`; IR mirror
  `DiffTypeContext::resolveType` `slang-ir-autodiff.h:144-310`. Rationale comments
  (slang-check-expr.cpp:6085-6092): reverse mode must ACCUMULATE the differential, so the pair
  needs writable storage. Transpose assumes one writable BorrowInOut address to accumulate into
  (`slang-ir-autodiff-transpose.cpp:606-618`).
- DifferentialPair: `source/slang/core.meta.slang:804-884` — `p`/`d` are GETTER-ONLY PROPERTIES,
  not fields (matters for member-mode resolution: the mode names members that are properties).
- Precedent for 1→N param split: `hoistEntryPointParameterFromStruct`
  `slang-ir-legalize-varying-params.cpp:3125-3224` (entry-point struct → per-field params);
  `_addOutParam` `slang-ir-legalize-types.cpp:2832-2874`; `lowerOutParameters`
  `slang-ir-lower-out-parameters.cpp:427-503` rewrites func type + call sites.
- AD2.0 `kIROp_BwdCallableFuncType` (`slang-ir-autodiff.h:382-417`) ALREADY splits pair params
  internally (primal→context struct, differential→bare T.Differential param with transposed
  direction). The monolithic `inout DifferentialPair` exists only at the public surface.

## Candidate approaches
### Approach A: front-end desugar — split decorated struct param into N real params before FuncType formation
- Where: semantics of `as:<mode>` param during func-type construction / lower-to-ir param lowering
  (`slang-lower-to-ir.cpp:3810-3855`, `slang-check-shader.cpp:3117`); member accesses rewritten.
- Behaviour delta: `as:bwd_in DifferentialPair<float> x` becomes `in float x_p, out float x_d`;
  overload resolution, mangling, call-site checking see N params natively.
- Tradeoffs: all IR consumers unchanged (they reason per whole param); strong precedent (above);
  matches the issue's own "natural lowering". But loses the nominal struct type in
  signatures/mangling/reflection; `x.d` access must rewrite to a param ref; DifferentialPair
  members are properties — desugar must resolve property→mode mapping.
- Risk: signature/mangling compatibility for synthesized autodiff signatures (API-visible change).
### Approach B: keep one parameter, carry per-member modes as a decoration/type wrapper; teach all consumers
- Where: new mode wrapper or param decoration; per-member l-value checks in
  `slang-check-expr.cpp:4495-4620`; per-member fixups in `addArg`; update the ~15
  `IROutParamTypeBase` consumers; emitters.
- Behaviour delta: signature type literally reads `as:bwd_in DifferentialPair<float>` (the issue's
  aesthetic goal: "the type itself documents the convention").
- Tradeoffs: preserves nominal parameter identity; LARGE blast radius — every direction-consuming
  pass/emitter must understand member modes. Semantic tension: transpose accumulates into the
  differential (`+=`), which conflicts with `out d` (uninitialized on entry) — the synthesized
  wrapper would need zero-init, or `out` member modes are only valid on user-authored derivatives.
- Risk: highest — consumer-by-consumer auditing; the accumulation-vs-`out` semantics need a design
  decision before any code.
### Approach C: autodiff-only scope — change the synthesized bwd signature convention, no new syntax
- Where: the three mirrored synthesis sites only (slang-ast-type.cpp:866, slang-check-expr.cpp:6113,
  slang-ir-autodiff.h:237-244): split the pair param into primal-in + differential-out params.
- Tradeoffs: smallest blast radius; solves the stated motivation; no new language surface. But
  breaking change to the public autodiff signature convention; doesn't deliver the general feature;
  still hits the accumulation tension for `inout` originals.
- Risk: breaking user code written against current bwd signature shape.

## Recommended path
Design decision FIRST (this is a language-design proposal from a core-team member — park for
maintainer direction). If adopted, Approach A is the principled implementation shape: only the
whole-param wrapper invariant survives contact with the IR, and the 1→N split has direct precedent.
Load-bearing design questions for the maintainers:
1. Accumulation semantics: transpose's contract is accumulate-into-writable-storage; a true
   `out d` (undef on entry) changes that. Is `as:bwd_in` purely a user-signature feature with the
   synthesized caller adapting (zero-init/forward), or does it change propagation semantics?
2. Members named by the mode are PROPERTIES on DifferentialPair (getter-only `p`/`d`) — how does
   `passing_mode` resolution map member names, and does `x.d = ...` require a setter or a new
   write path?
3. Surface vs mangling: does `as:<mode>` appear in mangled names/reflection (Approach B) or is it
   sugar that disappears into N params (Approach A)?
4. Interaction with the AD2.0 calling convention, which already splits pairs internally.

## Sources
- Local code digests (3 subagents): passing-mode chain, autodiff synthesis sites, param-splitting precedent.
- DeepWiki: mode is a whole-param wrapper; no per-member mechanism; bwd pair is inout because reverse
  mode must accumulate the differential.
- Related issues: #13831, #13832, #14105 (same author's passing-mode design arc). No duplicates.
