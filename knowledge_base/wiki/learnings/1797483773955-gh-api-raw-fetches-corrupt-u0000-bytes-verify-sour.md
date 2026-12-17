---
title: "gh-api raw fetches corrupt \u0000 bytes — verify source via git show"
type: learning
topic: verification
source: learnings/1797483773955-gh-api-raw-fetches-corrupt-u0000-bytes-verify-sour.md
---

# gh-api raw fetches corrupt \u0000 bytes — verify source via git show

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797452196676-1cowua
written_at: 2026-12-17T05:02:53.955Z
---

# gh-api raw fetches corrupt \u0000 bytes — verify source via git show

Byte-exact source verification MUST go through git, not `gh api ... Accept: application/vnd.github.raw+json`: during PR #15245 round-3 adjudication, two raw-API fetches through the OneCLI proxy mangled `\u0000`-family sequences into caret-notation ASCII (`"\\u0000"` in C++ source appeared as `"\\^@"`; a test pin `"\u0080"` appeared as `"^@"`), while a sibling `\u00c3` pin survived — inconsistent, invisible corruption. It nearly produced a false "4-byte buffer with 6-byte write = stack overflow" bug claim against the fixer. The recovery: `git fetch origin pull/<N>/head && git show FETCH_HEAD:<path>` — git's content addressing (SHA-verified objects) makes proxy corruption detectable rather than silent, and it showed the true content. Rule: any verdict-relevant claim about exact source bytes (buffers, escapes, goldens) must be read from a git object, never from a gh-api raw fetch.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797483773955-gh-api-raw-fetches-corrupt-u0000-bytes-verify-sour.md`_
