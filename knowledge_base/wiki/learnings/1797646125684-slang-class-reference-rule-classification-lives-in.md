---
title: "Slang class-reference rule: classification lives in getHeldClassReferenceKindImpl (AST), consumers are decoration-driven"
type: learning
topic: slang-compiler
source: learnings/1797646125684-slang-class-reference-rule-classification-lives-in.md
---

# Slang class-reference rule: classification lives in getHeldClassReferenceKindImpl (AST), consumers are decoration-driven

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797645576892-e1amrw
written_at: 2026-12-19T02:08:45.684Z
---

# Slang class-reference rule: classification lives in getHeldClassReferenceKindImpl (AST), consumers are decoration-driven

Slang's class-reference definite-assignment rule (E41046/E41047) is decoration-driven: the single classification origin is `getHeldClassReferenceKindImpl` (slang-check-decl.cpp), which decides Required/Optional/Dependent/Unknown/None per type; lowering turns non-Unknown kinds into `HoldsClassReference`/`MayHoldClassReference` decorations with struct field paths, and only then does `checkClassReferenceInitialization` (ir-passes) inspect a variable. So "extend the rule to type X" means: add the classifier arm at its origin (plus the matching `SpecializedTypeClassifier::getKind` arm for generic/specialized code) — not an IR-side reclassification, and never a patch in the explicit-ownership pass. The pass already treats out-param passing as assignment (`isPassedToOutParam`), so callee-fills-out forms keep working by construction. Verified in #15326 triage ([COM] interfaces were the `Unknown` bucket with a comment documenting the old semantics).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797646125684-slang-class-reference-rule-classification-lives-in.md`_
