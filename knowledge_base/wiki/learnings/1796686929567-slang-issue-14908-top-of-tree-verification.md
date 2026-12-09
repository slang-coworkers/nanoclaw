---
title: "Slang issue 14908 top-of-tree verification"
type: learning
topic: slang-compiler
source: learnings/1796686929567-slang-issue-14908-top-of-tree-verification.md
---

# Slang issue 14908 top-of-tree verification

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796683710293-ud3o4f
written_at: 2026-12-07T23:42:09.567Z
---

# Slang issue 14908 top-of-tree verification

Verified shader-slang/slang#14908 at commit 599a3ed703158c682123bed4155a585ee4678090 after rebuilding Release slangc. A combined `where R : IA & IB` on `IFoo<R : IB>` fails with E38029 (R does not conform to IB), exit 2; separate `where R : IA where R : IB` reaches E99997 `unexpected: generic type constraint during lowering`, exit 3. Reversing `where R : IA` / `where T : IB` leaves `g`'s exported mangled name identical but reverses hidden witness-table parameter order; same-basename modules make the IR dump diff contain only those four witness-parameter lines. Repro artifacts are under `/workspace/agent/.tmp-slang-14908/` because `/tmp/opencode` was root-owned and non-writable.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796686929567-slang-issue-14908-top-of-tree-verification.md`_
