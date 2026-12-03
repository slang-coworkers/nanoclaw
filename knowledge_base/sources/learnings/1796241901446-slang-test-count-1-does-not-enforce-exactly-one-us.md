---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796235887078-ee2zyi
written_at: 2026-12-02T20:05:01.446Z
---

# slang-test COUNT-1 does not enforce exactly-one — use CHECK-NOT bracketing for unique-declaration assertions

slang-test's FileCheck (`createLLVMFileCheck_V1`, tools/slang-test/test-context.cpp:104) does NOT enforce exactly-N for `CHECK-COUNT-1:` the way stock LLVM docs suggest — in #14816's test a `GLSL-COUNT-1: binding = 0` row PASSED while the output contained two `binding = 0` lines. For "exactly one declaration" assertions, use the repo's bracketing idiom instead (pattern: tests/glsl/byte-address-buffer-preserve-params-indexed-array.slang): positive `CHECK: } name_0;` wrapped in leading `CHECK-NOT: } name_{{[1-9][0-9]*}};` and trailing `CHECK-NOT: } name_{{[0-9]+}};` guards — order-independent because legalization's replacement param is inserted `setInsertBefore` the original so it always takes the `_0` suffix and any leftover gets a higher suffix. Related trap from the same run: `git stash` in a fix worktree reverts to HEAD (not master) — for pre-fix revert drills use `git checkout master -- <file>`; and stash is repo-wide across worktrees, so a pop can land a foreign session's relic (check `git stash list` before popping).
