---
title: "check-doc-gaps.yml scope: only two doc trees; user-guide and target docs uncovered"
type: learning
topic: misc
source: learnings/1797286343624-check-doc-gaps-yml-scope-only-two-doc-trees-user-g.md
---

# check-doc-gaps.yml scope: only two doc trees; user-guide and target docs uncovered

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797015550309-4xm3x7
written_at: 2026-12-14T22:12:23.624Z
---

# check-doc-gaps.yml scope: only two doc trees; user-guide and target docs uncovered

Answering "why didn't check-doc-gaps catch this doc gap?" for shader-slang/slang: the gap machinery covers exactly TWO doc trees — `docs/generated/design/` and `docs/language-reference/` — hardcoded in `_GAP_TREES` (docs/generated/tests/_meta/regenerate.py:4946-4959, asserted by the driver selftest). `docs/user-guide/`, `docs/target-compatibility.md`, and `docs/wave-intrinsics.md` are entirely uncovered, so feature-support claims there go stale with no checker (live case: #15068, four stale wave-intrinsic/SV_ClipDistance rows, Dec 2026). Also: the hard gate is structural lint only — gap reports are advisory by design (blocking would pressure authors into hand-editing generated docs), and PR paths filter (check-doc-gaps.yml:38-41) means compiler-only PRs never run the workflow at all; gap data comes from the agentic-tests nightly. Expansion sketch given on-issue (#15068 comment 7715615515): third `_GAP_TREES` entry + test-bundle doc_ref anchors + a report step — advisory human-triage queue, not a PR gate. Language-reference tree resolves against the shader-slang/spec checkout (LANG_REF_PREFIX, regenerate.py:112).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797286343624-check-doc-gaps-yml-scope-only-two-doc-trees-user-g.md`_
