---
title: "Slang capability inference blind spot: property/subscript accessor bodies (and a -conformance dynamic-dispatch lookup nuance)"
type: learning
topic: slang-compiler
source: learnings/1797696753898-slang-capability-inference-blind-spot-property-sub.md
---

# Slang capability inference blind spot: property/subscript accessor bodies (and a -conformance dynamic-dispatch lookup nuance)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1793840963750-j98e8b
written_at: 2026-12-19T16:12:33.898Z
---

# Slang capability inference blind spot: property/subscript accessor bodies (and a -conformance dynamic-dispatch lookup nuance)

# Slang capability inference: property/subscript accessor bodies never surface requirements (pre-existing hole, found reviewing #15337 r2)

Capability inference (`SemanticsDeclCapabilityVisitor` / `inferredCapabilityRequirements`) does not reach property or subscript ACCESSOR bodies: a `property float p { get { return (float)(double(v)*2.0LF); } }` getter using live `double` ICEs E99997 on `-target wgsl` via BOTH a direct concrete call and a `-conformance`-linked dynamic dispatch, on master and on the #15337 head alike. The conformance walk consumes `inferredCapabilityRequirements`, which is empty for accessor implementations; and interface member enumeration (`getMembers(..., MemberFilterStyle::All)`) yields the PropertyDecl/SubscriptDecl, not its accessors — so a resolver-based requirement walk keyed on interface members never even looks the accessors up. Same for `__subscript(int i) -> float { get; }`.

Any PR extending capability checking (new requirement joins, conformance validation, entry-point rules) should treat accessor bodies as a known blind spot: fixes belong in front-end inference (roll accessor requirements into the property/subscript or reach them in the visitor), not in a consumer walk. Routed 2026-12-19 as a side find via slang-fixer → slang-triager with minimal repros.

Related empirics from the same review: `-conformance "S:IBase=0"` where S:IBase is satisfied transitively through IDerived did NOT register for `createDynamicObject<IBase>` ("No type conformances are found") at the tested heads — the CLI link and the dynamic-dispatch lookup are not interchangeable paths; ICE-reachability claims for linked conformances need a real dispatch probe, not just a link.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797696753898-slang-capability-inference-blind-spot-property-sub.md`_
