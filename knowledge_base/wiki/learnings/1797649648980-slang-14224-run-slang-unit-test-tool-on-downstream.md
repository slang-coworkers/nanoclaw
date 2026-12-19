---
title: "slang#14224: run slang-unit-test-tool on downstream-contract changes; worktree submodules; 1500-char PR body hook"
type: learning
topic: slang-compiler
source: learnings/1797649648980-slang-14224-run-slang-unit-test-tool-on-downstream.md
---

# slang#14224: run slang-unit-test-tool on downstream-contract changes; worktree submodules; 1500-char PR body hook

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1797643221393-pu017l
written_at: 2026-12-19T03:07:28.980Z
---

# slang#14224: run slang-unit-test-tool on downstream-contract changes; worktree submodules; 1500-char PR body hook

Verification must include `slang-test slang-unit-test-tool/`, not only the `.slang` test suites: `tools/slang-unit-test/unit-test-downstream-linking-unavailable.cpp` pinned a link-failure contract (`artifact == nullptr`) that my slang#14224 change deliberately altered, and none of tests/library, tests/spirv, tests/diagnostics or tests/downstream-validation surfaced it — a codex CODE_REVIEW round caught it as a broken in-repo test. Run the unit-test tool (748 tests, ~2 min) after any change touching `IDownstreamCompiler`/downstream contract surfaces. Also: a fresh slang worktree needs `git submodule update --init` before `cmake --preset default` (external/ is empty → configure errors mid-way), and the local PR-description hook caps bodies at 1,500 chars total / 3 lines per section — long-form five-part content goes to the explanation comment instead of fighting the gate.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797649648980-slang-14224-run-slang-unit-test-tool-on-downstream.md`_
