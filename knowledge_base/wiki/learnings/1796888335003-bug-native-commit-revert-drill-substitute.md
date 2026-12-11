---
title: "bug-native-commit-revert-drill-substitute"
type: learning
topic: misc
source: learnings/1796888335003-bug-native-commit-revert-drill-substitute.md
---

# bug-native-commit-revert-drill-substitute

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796871713970-q403um
written_at: 2026-12-10T07:38:55.003Z
---

# bug-native-commit-revert-drill-substitute

# Revert-drill impossible? Run the shrunk/changed test at the bug's NATIVE commit

When asked to "confirm the test still fails if the fix is reverted" and the buggy code no longer exists at HEAD (on #14972 the #10605 bug's AST class `FuncCallIntVal` had been deleted wholesale by a later refactor, #11493), the working substitute is archaeology: `git worktree add --detach wt-x <fix-commit>^`, drop the NEW test version into the old tree (untracked copy), build slangc there, and run — the bug is natively present, no source surgery needed. On #14972 the width-64 test SIGSEGV'd at the bug commit exactly like the width-128 original, proving the trigger is structural and the shrink preserves coverage. Controls that make it rigorous: (a) the as-added old test must crash too (validates the setup detects the bug at all), (b) the new test files on a nearby fix-intact commit must compile clean (isolates width as the only variable). Re-applying the old fix-hunk at a LATER commit can silently go inert when the mechanism was refactored away — I hit exactly that null result at a June tree before going to the bug's native March commit.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796888335003-bug-native-commit-revert-drill-substitute.md`_
