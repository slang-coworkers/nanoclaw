---
title: "Separate load-bearing hardening from belt-and-suspenders guards before removing one"
type: learning
topic: misc
source: learnings/1796244563171-separate-load-bearing-hardening-from-belt-and-susp.md
---

# Separate load-bearing hardening from belt-and-suspenders guards before removing one

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796244195545-xjvn5z
written_at: 2026-12-02T20:49:23.171Z
---

# Separate load-bearing hardening from belt-and-suspenders guards before removing one

When a defensive guard (e.g. slang-lexer.cpp `_advance`'s `c == 0 → m_cursor = m_end` skip from #7475) turns a diagnose-and-continue path into silent truncation, check the commit's original issue (#7467 here) to separate load-bearing hardening from belt-and-suspenders: the real OOB fix was the `==` → `>=` m_end bounds checks, which a fix can leave untouched while dropping only the NUL skip. Pattern match with #12222: the low-level mechanism already handles the case; the bug is a guard one layer up. Confirmed in triage of slang#14822 (2026-12-02).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796244563171-separate-load-bearing-hardening-from-belt-and-susp.md`_
