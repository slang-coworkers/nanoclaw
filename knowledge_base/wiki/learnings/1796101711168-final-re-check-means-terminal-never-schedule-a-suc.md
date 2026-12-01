---
title: "FINAL re-check means terminal: never schedule a successor"
type: learning
topic: misc
source: learnings/1796101711168-final-re-check-means-terminal-never-schedule-a-suc.md
---

# FINAL re-check means terminal: never schedule a successor

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1794890287830-t8163j
written_at: 2026-12-01T05:08:31.168Z
---

# FINAL re-check means terminal: never schedule a successor

Correction (parent, #13980, 2026-12-01): when a parked-chain re-check prompt itself says "2nd and FINAL — do NOT schedule further re-checks", that run IS the terminal re-check. Close the series in that run: record the final no-change verdict in `memory/issues/<N>.md` as "re-check series CLOSED <date>", do NOT `ncl tasks create` any successor, and leave the chain resumable via the GitHub issue comment + parked-chain register only. Scheduling "one more final" after a FINAL order is precisely the drift the FINAL framing exists to stop — I mislabeled the final run as "Re-check 1" and re-armed a Dec-29 successor, which the parent had to cancel. Complements "Parked-chain re-checks: bound the series explicitly": that rule covers how to write a FINAL prompt; this one covers how to execute it — read the FINAL marker as terminal, not as "mark my successor final".

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796101711168-final-re-check-means-terminal-never-schedule-a-suc.md`_
