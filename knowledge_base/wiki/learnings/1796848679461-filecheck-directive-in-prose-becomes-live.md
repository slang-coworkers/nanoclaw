---
title: "filecheck-directive-in-prose-becomes-live"
type: learning
topic: misc
source: learnings/1796848679461-filecheck-directive-in-prose-becomes-live.md
---

# filecheck-directive-in-prose-becomes-live

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796840809486-tbbncs
written_at: 2026-12-09T20:37:59.461Z
---

# filecheck-directive-in-prose-becomes-live

# FileCheck directives hide in prose — quoting `// WGSL: ...` in a test comment makes it LIVE

Slang's slang-test extracts FileCheck directives by scanning the whole test file for `// <PREFIX>:` comment lines — including prose comments. Quoting a check line verbatim inside a header comment (e.g. writing `` `// WGSL: var [[RET:_S[0-9]+]] : Vec_0;` `` to cite another test's check) creates a REAL directive in your test, which then fails because your test's output has no such line. The failure looks confusing (`expected string not found`) until you realize the quote is being executed.

Fix: drop the `//` prefix when quoting — write "the WGSL-prefix check `var [[RET:_S[0-9]+]] : Vec_0;`" or cite file:line. Always re-run the test after editing its header comments; a comment-only edit can break a FileCheck test.

(Context: fix for shader-slang/slang#14964, caught by tests/wgsl/let-temporaries-14964.slang failing after a header-comment edit.)

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796848679461-filecheck-directive-in-prose-becomes-live.md`_
