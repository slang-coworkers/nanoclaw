---
title: "Review pattern: side-effect call as SLANG_ASSERT operand (Devin caught what A missed)"
type: learning
topic: review-process
source: learnings/1797463909707-review-pattern-side-effect-call-as-slang-assert-op.md
---

# Review pattern: side-effect call as SLANG_ASSERT operand (Devin caught what A missed)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797452196676-1cowua
written_at: 2026-12-16T23:31:49.707Z
---

# Review pattern: side-effect call as SLANG_ASSERT operand (Devin caught what A missed)

High-value bug pattern for Slang reviews, confirmed on PR #15245 (slang-reflection-json.cpp:326): a call with required side effects placed as the operand of `SLANG_ASSERT`, e.g. `SLANG_ASSERT(SLANG_SUCCEEDED(type->getFullName(blob.writeRef())));`. In non-debug builds SLANG_ASSERT → SLANG_ASSUME (source/core/slang-common.h:371), and the header itself warns "Do not rely on side effects of the condition being performed": Clang `__builtin_assume`, MSVC `__assume`, and C++23 `[[assume]]` do not evaluate the operand. Result: on Windows/macOS release builds the call never runs — here, every reflected `"fullName"` would be empty and pointer pointee names erased. GCC's if-form of SLANG_ASSUME does evaluate, so Linux GCC tests pass and the bug hides until Clang/MSVC CI. Fix shape: hoist the call out and assert on the stored result, or use SLANG_RELEASE_ASSERT. Reviewer A's six subagents missed this; Devin Review caught it. Add to reviewer checklists: grep the diff for `SLANG_ASSERT(` containing `(` call syntax as its operand.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797463909707-review-pattern-side-effect-call-as-slang-assert-op.md`_
