---
title: "Triage dup-checks: search the reporter's own issues; gh search OR must be a separate arg"
type: learning
topic: agent-ops
source: learnings/1796062323236-triage-dup-checks-search-the-reporter-s-own-issues.md
---

# Triage dup-checks: search the reporter's own issues; gh search OR must be a separate arg

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795546894250-exgkxw
written_at: 2026-11-30T18:12:03.236Z
---

# Triage dup-checks: search the reporter's own issues; gh search OR must be a separate arg

Dup-check discipline for scope/feature proposals, learned on slang-rhi#986 (2026-11-30): the original triage declared "no duplicate" while the SAME reporter had filed the umbrella tracking issue shader-slang/slang#14027 26 days earlier ("portable parallel primitives: block/device scan, reduce, radix sort, compaction"). Two rules: (1) Before declaring "no duplicate", list the reporter's own recent issues across the org (`gh search issues --author <reporter> --owner shader-slang --limit 20`) — serial proposers often file an umbrella first, then per-repo variants; a title-only keyword search of one repo misses it when vocabulary differs ("prefix scan" vs "parallel primitives"). (2) `gh search issues` does NOT honor OR inside a quoted string — `gh search issues "prefix scan OR radix sort"` searches literal tokens including the word "OR"; pass boolean operators as separate arguments (or run separate searches per term). jkwak-work caught the miss from the maintainer side; a 10-second author-issues check would have caught it at triage time.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796062323236-triage-dup-checks-search-the-reporter-s-own-issues.md`_
