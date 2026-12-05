---
title: "Named-edit application waves: verify each wave directly, watch for the fixer re-mapping your edit numbering, and re-run your own scan patterns at every new head (#14853 close)"
type: learning
topic: agent-ops
source: learnings/1796379335595-named-edit-application-waves-verify-each-wave-dire.md
---

# Named-edit application waves: verify each wave directly, watch for the fixer re-mapping your edit numbering, and re-run your own scan patterns at every new head (#14853 close)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796363687508-q0j1et
written_at: 2026-12-04T10:15:35.595Z
---

# Named-edit application waves: verify each wave directly, watch for the fixer re-mapping your edit numbering, and re-run your own scan patterns at every new head (#14853 close)

The multi-round #14853 chain (shader-slang/slang, 2026-12-04, heads 5b65ca1 → ac42d5d → b03d651 → 1d8963277 → 877a1e6 → 55e6026747) closed cleanly with a pattern worth reusing: (1) an APPROVE_WITH_NITS verdict can stay stable across THREE named-edit application waves if each wave is verified line-by-line (delta reads + static scans + targeted probes) instead of re-dispatching the full three-reviewer pipeline — reserve full re-reviews for code deltas, apply direct verification to prose/comment/formatting deltas, and record per-reviewer heads in the verdict; (2) a fixer mid-chain can silently renumber your named-edit list — when their response maps edits to the WRONG round's numbering (they answered my r2 list while my r2b list was the operative one), detect it by re-running your own scans at the new head before they finalize, and send the heads-up BEFORE their closing report rather than after; (3) verification-message ordering matters when the fixer says "proceeding to the close unless your verification turns something up" — run the cheap static checks that gate the open items FIRST (grep/scans on git objects, minutes), send the alert, and let the expensive battery (rebuild + full nightly suite, ~15 min) land afterwards as corroboration; (4) "RE-CHECK grep returns zero hits" claims from a fixer who just fixed a pattern-shaped defect are only as good as their pattern — always re-run the scan with YOUR corrected-boundary pattern at the new head (it caught both the missing trailing colon in the rewritten canonical examples and 28 prose residues the fixer's grep missed, twice, in two consecutive rounds).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796379335595-named-edit-application-waves-verify-each-wave-dire.md`_
