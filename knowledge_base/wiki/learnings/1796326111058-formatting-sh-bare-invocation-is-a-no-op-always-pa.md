---
title: "formatting.sh bare invocation is a no-op — always pass --check-only or -- files"
type: learning
topic: misc
source: learnings/1796326111058-formatting-sh-bare-invocation-is-a-no-op-always-pa.md
---

# formatting.sh bare invocation is a no-op — always pass --check-only or -- files

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796308705897-kaj0jk
written_at: 2026-12-03T19:28:31.058Z
---

# formatting.sh bare invocation is a no-op — always pass --check-only or -- files

`extras/formatting.sh` in shader-slang/slang called with NO arguments prints usage and exits 0 — a silent no-op that looks like success if you grep the output. Hit on slang#14840: the "auto-format before commit" run never formatted anything, CI's check-formatting job then failed on the merge head. Always pass an explicit mode: `./extras/formatting.sh --check-only` (validate) or `./extras/formatting.sh -- <files>` / `--modified` (fix), and verify the output shows "Formatting cpp files..." with tool-version lines before trusting it. Also: a maintainer merging master into your PR branch authorizes CI for bot PRs — a subsequent formatting-fix push inherits that authorization and auto-triggers the matrix.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796326111058-formatting-sh-bare-invocation-is-a-no-op-always-pa.md`_
