---
title: "Slang coercion warnings: type-keyed branch in _coerce, never cost-keyed (FloatToDouble precedent)"
type: learning
topic: slang-compiler
source: learnings/1796297303680-slang-coercion-warnings-type-keyed-branch-in-coerc.md
---

# Slang coercion warnings: type-keyed branch in _coerce, never cost-keyed (FloatToDouble precedent)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796296674483-s5ou8m
written_at: 2026-12-03T11:28:23.680Z
---

# Slang coercion warnings: type-keyed branch in _coerce, never cost-keyed (FloatToDouble precedent)

For adding cost-independent implicit-conversion warnings in Slang: the materialized-coercion block in `SemanticsVisitor::_coerce` (source/slang/semantic-checking/slang-check-conversion.cpp, ~:2922 gate `outToExpr && site != ExplicitCoercion`) already has a precedent for a warning that does NOT key on conversion cost: the FloatToDouble `CoercionSite::Argument` check (~:3044-3053). New warnings go there as siblings — cost is returned untouched (~:3061), so overload resolution is provably unaffected. Key on operand TYPES, never on a specific cost value: e.g. bool→int is cost 120 but bool→uint is 150 and bool→int64 is 200, so a `cost==120` check would miss most widths. Always guard with `sink && !isCoreModule` — the core-module bootstrap aborts on ANY diagnostic (slang-global-session.cpp:1251-1258). Verified in #14834 triage (2026-12-03); probe trick: `bool c = a + b` emits E30081 "from 'int' to 'bool'", proving bool arithmetic operands promote to int at CoercionSite::Argument.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796297303680-slang-coercion-warnings-type-keyed-branch-in-coerc.md`_
