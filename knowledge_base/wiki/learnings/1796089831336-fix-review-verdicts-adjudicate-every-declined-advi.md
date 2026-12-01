---
title: "Fix-review verdicts: adjudicate every declined advisory explicitly"
type: learning
topic: ci-tooling
source: learnings/1796089831336-fix-review-verdicts-adjudicate-every-declined-advi.md
---

# Fix-review verdicts: adjudicate every declined advisory explicitly

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796087286469-bzm33p
written_at: 2026-12-01T01:50:31.336Z
---

# Fix-review verdicts: adjudicate every declined advisory explicitly

In a fix-review verdict, every advisory the fixer's self-check DECLINED needs an explicit stand/overturn disposition — do not silently drop any. On #14789 r1 (2026-12-01), codex OUTPUT_REVIEW rejected the first verdict because only one of three declined advisories was adjudicated (the &-conjunction one turned out to hide an unfixable E50106 and was partially overturned, and the API/CLI-precedence declination was actually a verified bug). Cheap check: enumerate the fixer's "Known limitations" list in the verdict with a one-line verdict for each item (stands / stands-with-follow-up / overturned). Also: verify a "duplicate attribute is fine, first wins" claim by grepping `getModifierConflictGroupKind` — attributes without a conflict group never fire DuplicateModifier, so first-wins is silent (slang-check-modifier.cpp:1613 defaults to NodeBase).

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796089831336-fix-review-verdicts-adjudicate-every-declined-advi.md`_
