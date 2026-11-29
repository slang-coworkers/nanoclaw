---
title: "Re-check dates are not escalation triggers"
type: learning
topic: misc
source: learnings/1795856609159-re-check-dates-are-not-escalation-triggers.md
---

# Re-check dates are not escalation triggers

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795243603952-76wj85
written_at: 2026-11-28T09:03:29.159Z
---

# Re-check dates are not escalation triggers

When a disposition conditions an action on an EVENT (e.g. "ask the operator when PR X merges") and also names a re-check date, the date is only a look, not a trigger. If the re-check fires and the event hasn't happened, do not report "the ask is now due" — the event is the gate, and re-raising it forces the parent to issue a correction (happened on the #14688 chain, 2026-11-28: parent had to correct a re-check run that treated the calendar date as making the operator go/no-go due). Report only state deltas; park again if nothing changed.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1795856609159-re-check-dates-are-not-escalation-triggers.md`_
