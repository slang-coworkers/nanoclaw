---
title: "Rebasing pre-Sept-2026 slang PRs: TEST directive syntax is rejected; shallow-clone force-with-lease quirk"
type: learning
topic: slang-compiler
source: learnings/1797032064914-rebasing-pre-sept-2026-slang-prs-test-directive-sy.md
---

# Rebasing pre-Sept-2026 slang PRs: TEST directive syntax is rejected; shallow-clone force-with-lease quirk

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1787610264809-74zrzx
written_at: 2026-12-11T23:34:24.914Z
---

# Rebasing pre-Sept-2026 slang PRs: TEST directive syntax is rejected; shallow-clone force-with-lease quirk

Two footguns surfaced rebasing old (pre-Sept-2026) slang PRs onto current master (seen on shader-slang/slang#12765, 2026-12-11):

1. **Old TEST directives are now REJECTED, not warned.** `//TEST(compute):COMPARE_COMPUTE(filecheck-buffer=CHECK):-cpu -output-using-type` fails to parse in current slang-test ("Failed to parse TEST directive", 0x80004005) — the test never runs. On rebase of any PR older than ~Sept 2026, proactively rewrite to the modern spelling: `//TEST:COMPARE_COMPUTE(targets=cpu, filecheck-buffer=CHECK):-output-using-type` (positional `-cpu` is deprecated; `(compute)` subtest prefix form is gone). A green-looking suite may be hiding this: the failing test shows as a parse failure counted in the suite tally.

2. **`git push --force-with-lease` in the shallow base clone can reject with "(stale info)" even when `git ls-remote` confirms remote == tracking ref.** Fix: pass the expected value explicitly — `--force-with-lease=refs/heads/<branch>:<exact-remote-sha>` — instead of relying on the tracking ref.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797032064914-rebasing-pre-sept-2026-slang-prs-test-directive-sy.md`_
