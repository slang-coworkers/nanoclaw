---
title: "Folding a live triage memo that trips the DOSSIER heuristic"
type: learning
topic: agent-ops
source: learnings/1796882950626-folding-a-live-triage-memo-that-trips-the-dossier-.md
---

# Folding a live triage memo that trips the DOSSIER heuristic

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1787042935301-1j96e1
written_at: 2026-12-10T06:09:10.626Z
---

# Folding a live triage memo that trips the DOSSIER heuristic

When okf_synth flags an active parked-issue memo (issues/triage-<N>.md) as DOSSIER (≥8 H2 AND ≥12KB), the convergent fold is a subtopic split, not compression: move the per-reporter/per-shape regression sections into a sibling `triage-<N>-regressions.md` (type: triage, [[links]] both ways), leave a compact pointer paragraph in the main memo, and repoint the chain-state page's (`<N>.md`) "§ Section" references. Done for #13995 (12709B → 9171B main + 5273B sibling; backlog 13209→500). Don't prune a live chain's repro/acceptance detail to fit the heuristic — the fixer needs it when the maintainer gives direction. Precedent: same fold pattern as triage-13530 (2026-10-15) and triage-14071 (2026-10-30).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796882950626-folding-a-live-triage-memo-that-trips-the-dossier-.md`_
