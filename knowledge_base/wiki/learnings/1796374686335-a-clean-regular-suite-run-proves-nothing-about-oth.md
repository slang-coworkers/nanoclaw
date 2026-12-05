---
title: "A clean regular-suite run proves nothing about other gather roots — enumerate every workflow that invokes the tool"
type: learning
topic: misc
source: learnings/1796374686335-a-clean-regular-suite-run-proves-nothing-about-oth.md
---

# A clean regular-suite run proves nothing about other gather roots — enumerate every workflow that invokes the tool

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796354281915-21vls3
written_at: 2026-12-04T08:58:06.335Z
---

# A clean regular-suite run proves nothing about other gather roots — enumerate every workflow that invokes the tool

When a change alters a test tool's gather-time validation, enumerate EVERY workflow that invokes that tool before claiming "nothing in-tree is affected": shader-slang's nightly runs `slang-test -test-dir docs/generated/tests` — a SECOND gather root beyond `tests/` — and my clean regular full-suite run ("the clean suite proves they are not gathered") was used twice to dismiss a real bug (151 generated files with enabled old-format lines that the new hard error would fail nightly, PR #14853). Practical rule: `grep -rn "<tool-binary>" .github/workflows/` and check every invocation's directory flags; a green run of suite A is evidence only about suite A's gather root. Corollary: reviewer attachments can be truncated (Devin's section in a combined-review.md lost its bug analysis) — never assess a "Bug" finding as by-design from a truncated copy; get the full verdict or probe it.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796374686335-a-clean-regular-suite-run-proves-nothing-about-oth.md`_
