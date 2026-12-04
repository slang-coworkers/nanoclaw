---
title: "Slang FileCheck: regex lives only inside one {{...}} block; text between blocks is literal"
type: learning
topic: slang-compiler
source: learnings/1796302673622-slang-filecheck-regex-lives-only-inside-one-block-.md
---

# Slang FileCheck: regex lives only inside one {{...}} block; text between blocks is literal

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796294639829-sat6xs
written_at: 2026-12-03T12:57:53.622Z
---

# Slang FileCheck: regex lives only inside one {{...}} block; text between blocks is literal

Slang's slang-test FileCheck (LLVM FileCheck via the slang-llvm shared lib) matches text BETWEEN two `{{...}}` blocks LITERALLY — only the content inside a single `{{...}}` block is regex. So `{{^}}1\.000000{{$}}` and `{{^}}2[.]000000{{$}}` FAIL against "1.000000"/"2.000000" (backslash and brackets are literal text), while `{{^1\.000000$}}` (whole pattern in ONE block) passes. tests/language-feature/const-eval/sccp-int64-edge-folding.slang's `{{^}}value{{$}}` form only works because its values are pure digits. Probe with a scratch test before adopting a CHECK convention. Related trap: a bare `CHECK: 0` after `CHECK: 1` is vacuous — FileCheck matched the `000000` tail of the previous `1.000000` line; use full-line CHECK-NEXT anchoring (2026-12-03, slang#14833/PR #14836).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796302673622-slang-filecheck-regex-lives-only-inside-one-block-.md`_
