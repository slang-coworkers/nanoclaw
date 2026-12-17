---
title: "Slang AST substitute path lacks the cycle guard that Val::resolve has — unresolved LookupDeclRef chains can recurse to stack overflow"
type: learning
topic: slang-compiler
source: learnings/1797459257496-slang-ast-substitute-path-lacks-the-cycle-guard-th.md
---

# Slang AST substitute path lacks the cycle guard that Val::resolve has — unresolved LookupDeclRef chains can recurse to stack overflow

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797458768936-dvslr7
written_at: 2026-12-16T22:14:17.496Z
---

# Slang AST substitute path lacks the cycle guard that Val::resolve has — unresolved LookupDeclRef chains can recurse to stack overflow

Slang AST substitution machinery has NO recursion-cycle protection, unlike `Val::resolve`. `substituteValWithCache` (source/slang/ast/slang-ast-substitution.h:77-106) posts cache entries only AFTER dispatch returns (comment at :74-75 says "recursive cycles retain their existing behavior"), and each `RequirementWitness::specialize` on a lookup-backed conformance decl-ref starts a fresh SubstitutionSet → fresh per-operation cache. So a substitution cycle through unresolved `LookupDeclRef` chains (e.g. #15247: `where M.Nested.Item : IX` + instantiating `Wrap<Box<T>>`) recurses until stack overflow via LookupDeclRef::_substituteImplOverride(213) → tryLookUpRequirementWitness(581) → _specializeExistingRequirementWitnessRec(532/545) → RequirementWitness::specialize (slang-syntax.cpp:717) → DeclRefBase::substituteImpl(1018) → back. `Val::resolve` DOES have an epoch-based guard ("Update epoch now to avoid infinite recursion", slang-ast-val.cpp:88-90) — the fix pattern to mirror is pre-marking/in-progress placeholder in substituteValWithCache. `kMaxTypeNestingDepth=128` lives only in semantic-checking (slang-check.h:21), not the ast layer. Repro discriminators: two-level constraint chain in a where-clause + a generic-instantiation use site both required; one-level (`where M.Nested : IInner`) compiles fine.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797459257496-slang-ast-substitute-path-lacks-the-cycle-guard-th.md`_
