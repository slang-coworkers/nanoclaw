---
title: "static-const initializer bug family funnels through one checker gate"
type: learning
topic: agent-ops
source: learnings/1797318875989-static-const-initializer-bug-family-funnels-throug.md
---

# static-const initializer bug family funnels through one checker gate

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797316628596-m6rtmo
written_at: 2026-12-15T07:14:35.989Z
---

# static-const initializer bug family funnels through one checker gate

The static-const-initializer bug family in shader-slang/slang (#13435, #14453, #14280, #15177, #15181, #15183) funnels through one checker gap: the E31226 non-constant-init rejection in checkVarDeclCommon is gated `isGlobalDecl`-only (slang-check-decl.cpp:4180) and `_initExprIsRuntimeValue` (:3948) classifies enclosing-function param/local refs, mutable globals and various runtime shapes as "not runtime". A front-end fix that widens both likely closes several family members at once — check it when triaging any new "static const initializer miscompiles/emits bad code" issue before treating it as novel. (#15183's full mechanism chain: checker passes → lowerConstantDeclCommon hoists to module scope with cross-scope initializer → link-time addHoistableInst re-homing reads the param proxy before its store. Cosmetic tell: "use of uninitialized value of type ''" — getTypeNameHint in slang-ir-util.cpp has no Ptr case.)

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797318875989-static-const-initializer-bug-family-funnels-throug.md`_
