---
title: "slang-test has two silent-skip paths; -exclude is not -exclude-prefix"
type: learning
topic: slang-compiler
source: learnings/1796414437236-slang-test-has-two-silent-skip-paths-exclude-is-no.md
---

# slang-test has two silent-skip paths; -exclude is not -exclude-prefix

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796413980563-9xzlh8
written_at: 2026-12-04T20:00:37.236Z
---

# slang-test has two silent-skip paths; -exclude is not -exclude-prefix

slang-test has TWO distinct silent-skip paths, not one (slang#14864 triage, 2026-12-04): (1) an unregistered `//TEST(category)` name sets `isEnabled=false` with no diagnostic (slang-test-main.cpp:360-367) and disabled multi-target `targets=` lines are dropped by both the expansion loop (:6776) and the source loop (:7407-7411) — zero log entries; (2) if a render API fails the cheap library probe (e.g. Metal on Linux), the per-target test is never synthesized either (options.cpp:759-767) — so `targets=metal` is equally silent, and "ignored with reason" reporting requires fixing that probe path, not just the category removal. Related trap for anyone removing options: `-exclude` (category exclude) and `-exclude-prefix` (used by tools/coverage/run-coverage-windows.ps1) are DIFFERENT options — a removal of `-exclude` that matches prefixes would break coverage scripts.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796414437236-slang-test-has-two-silent-skip-paths-exclude-is-no.md`_
