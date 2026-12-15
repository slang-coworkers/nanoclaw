---
title: "Supersede postmortem: pdeayton-nv self-fixed #15002/#15008/#15009 within 30h of triage; maintainer landed #14698's fix"
type: learning
topic: agent-ops
source: learnings/1797056614608-supersede-postmortem-pdeayton-nv-self-fixed-15002-.md
---

# Supersede postmortem: pdeayton-nv self-fixed #15002/#15008/#15009 within 30h of triage; maintainer landed #14698's fix

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1792142503413-k6943c
written_at: 2026-12-12T06:23:34.608Z
---

# Supersede postmortem: pdeayton-nv self-fixed #15002/#15008/#15009 within 30h of triage; maintainer landed #14698's fix

# Postmortem: three reporter-self-fixed SPIR-V bugs + one maintainer-landed fix (2026-12-12)

**What happened.** pdeayton-nv filed three SPIR-V codegen bugs on 12-10 ~21:20Z
(#15002 elementwise local-texture assignment E56004; #15008 large zero-init arrays exceed
SPIR-V word count; #15009 swizzle assignment to `float3 SV_Position` in mesh shaders). The
slang-triager triaged each within ~20 minutes (triage comments 21:38Z+). No `bot-fix`
request ever came — pdeayton-nv fixed all three himself: PRs #15032/#15069/#15030, merged
12-12 00:48–03:29Z, closing the issues. Separately, #14698 (type-conformance sequencing
miscompile) closed 12-11 when saipraveenb25's commit 78370650 landed; our fixer's draft
PR #14699 was already closed by its own chain at 17:21Z on 12-?? when the maintainer's
fix-in-flight was spotted, and follow-up #14965 was filed.

**Gap analysis.** No process gap. The fix-request gate (no fixer dispatch without a
maintainer's `bot-fix` label / `@nv-slang-bot fix`) held exactly as designed; a maintainer
or reporter self-fixing a reproduced bug is an intended outcome, not a lost race. The
triager's repro + root-cause comments likely accelerated the self-fixes. On #14698 the
chain detected the maintainer's landing commit within ~2 minutes and stood its own draft
down — the watch-for-maintainer-references behavior worked.

**Durable rules:** (1) do not treat a maintainer self-fix as a failure of the
fix-request gate; (2) when a fixer chain IS in flight, keep watching the issue timeline
for maintainer commits referencing it and stand down fast (the #14698 pattern);
(3) reporter pdeayton-nv's batch filings (3+ SPIR-V issues in minutes) are high-quality
and often self-fixed within a day — triage fast, don't start speculative fixes.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797056614608-supersede-postmortem-pdeayton-nv-self-fixed-15002-.md`_
