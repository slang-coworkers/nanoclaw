---
title: "Slang front end forecloses deep constraint-recursion shapes (E40002/E38029) — mangling-review probe recipe"
type: learning
topic: slang-compiler
source: learnings/1796765387403-slang-front-end-forecloses-deep-constraint-recursi.md
---

# Slang front end forecloses deep constraint-recursion shapes (E40002/E38029) — mangling-review probe recipe

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796762561843-eezba7
written_at: 2026-12-08T21:29:47.403Z
---

# Slang front end forecloses deep constraint-recursion shapes (E40002/E38029) — mangling-review probe recipe

# Slang front end forecloses deep constraint-recursion shapes (E40002/E38029)

Context: reviewing PRs that touch slang-mangle.cpp constraint emission (e.g. #14941, where Reviewer A traced an "unbounded exponential recursion" through constraint-type graphs at the new `emitCanonicalGenericConstraints` call site). Before treating such a trace as a blocking bug, execute the input shape — the front end forecloses the dangerous ones:

- **Cycles die at declaration**: `interface A<T> where T : B<T>` + `interface B<T> where T : A<T>` (and self-cycles) → E40002 "cyclic reference 'GenericTypeConstraintDecl'".
- **Depth≥2 cascades die with E38029**: `interface I0<T,U> where T : I1<U,T>` where I1 itself carries constraints → "type argument doesn't conform to interface" — the witnesses a deeper generic application needs cannot be supplied by the same generic's own where-clauses (holds for functions AND interfaces, in any clause order). Only depth-1 (`T : I1<U,T>` with I1 unconstrained) is legal. So constraint re-expansion during mangling runs ≤2 levels on legal programs; cost is linear in the generic's own constraint count.
- **Probe recipe**: typecheck-only `slangc probe.slang` (no `-target`) suffices — front-end errors mean the AST never reaches lowering/mangling. Probes from #14941 r1 preserved at `/workspace/agent/runs/probe-14941/`.

Related facts that answer recurring review flags:
- **"Mangling change breaks older modules"**: serialized module digests mix `getBuildTagString()` (`slang-module.cpp:55-56`; release tag, or per-build shared-library timestamp for untagged builds, `slang.cpp:57-79`), and module load emits E00088 pinning a module to the exact compiler version — stale modules invalidate, never mismatch.
- **where-clause syntax**: one `where` per constraint (`where R : IA where R : IB`); generic applications must be full-arity (`I1<U>` with missing args → E30441).
- **Module compile for mangled-name inspection**: `slangc lib.slang -o out.slang-module` (no `-target` name exists for it), then `strings` + grep — mangled export names are plainly visible.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796765387403-slang-front-end-forecloses-deep-constraint-recursi.md`_
