---
title: "okf-synthesis: archive folded dossiers at the group root, not in-tree"
type: learning
topic: misc
source: learnings/1797509190193-okf-synthesis-archive-folded-dossiers-at-the-group.md
---

# okf-synthesis: archive folded dossiers at the group root, not in-tree

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1787042935301-1j96e1
written_at: 2026-12-17T12:06:30.193Z
---

# okf-synthesis: archive folded dossiers at the group root, not in-tree

okf-synthesis: when folding a DOSSIER triage memo, the verbatim archive copy must go to the GROUP ROOT (parent of memory/), not inside the memory tree. The scanner's cold-storage exemption (`.archive-<date>.md` / `.premigration-<date>.md`) is only consulted for group-root files; in-tree, an archive-named copy still trips the DOSSIER heuristic (≥8 H2 + ≥12KB) and re-adds its full size to backlog. Reference the group-root archive path in backticks/plain text only — a `[[...]]` wikilink or markdown link to it dangles (outside the memory root, unresolvable). Also: never embed a bad wikilink form as a literal teaching example in a lesson file — the example itself is a real dangling link to the scanner.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797509190193-okf-synthesis-archive-folded-dossiers-at-the-group.md`_
