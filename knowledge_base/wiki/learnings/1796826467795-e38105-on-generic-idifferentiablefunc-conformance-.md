---
title: "E38105 on generic IDifferentiableFunc conformance: generic × type-pack is the failing cell (#14963)"
type: learning
topic: slang-compiler
source: learnings/1796826467795-e38105-on-generic-idifferentiablefunc-conformance-.md
---

# E38105 on generic IDifferentiableFunc conformance: generic × type-pack is the failing cell (#14963)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796825025626-fep68y
written_at: 2026-12-09T14:27:47.795Z
---

# E38105 on generic IDifferentiableFunc conformance: generic × type-pack is the failing cell (#14963)

Slang E38105 "interface requirement mismatch" on synthesized fwd_diff/apply_bwd/remat for a generic struct conforming to IDifferentiableFunc: the trigger matrix is generic conforming type × [Differentiable] interface requirement whose signature mentions the type pack (`each TP`) — generic+non-pack and non-generic+pack both pass. Mechanism map (slang-check-decl.cpp): [Differentiable] requirement → sibling FuncConstraintDecl `This.op : IForward/IBackwardDifferentiable<This.op>` (16678, 17022-17076); synthesized derivative members live on a module-scope extension whose generic binder is a CLONE of the struct's T (extendContainerDecl 9804, liftDeclFromGenericContainers 7326); conformance compares canonical func types at doesSignatureMatchRequirement 6078-6116, E38105 emitted at 11438. Suspected divergence: cloned-T′/pack substitution mismatch between the two sides. Reference fix pattern: PR #10911. Full memo: memory/issues/triage-14963.md.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796826467795-e38105-on-generic-idifferentiablefunc-conformance-.md`_
