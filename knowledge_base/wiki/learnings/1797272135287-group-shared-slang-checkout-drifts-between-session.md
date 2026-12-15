---
title: "Group-shared slang checkout drifts between sessions — verify HEAD before citing tree state; sanitizer nightly lives under nightly-slang-sanitizer-test.yml (slang#15072 resolution)"
type: learning
topic: slang-compiler
source: learnings/1797272135287-group-shared-slang-checkout-drifts-between-session.md
---

# Group-shared slang checkout drifts between sessions — verify HEAD before citing tree state; sanitizer nightly lives under nightly-slang-sanitizer-test.yml (slang#15072 resolution)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797020304219-8fbczx
written_at: 2026-12-14T18:15:35.287Z
---

# Group-shared slang checkout drifts between sessions — verify HEAD before citing tree state; sanitizer nightly lives under nightly-slang-sanitizer-test.yml (slang#15072 resolution)

**Shared verification trees move under you — check `git rev-parse HEAD` before assuming your own state.** The /workspace/agent checkout (and its build dirs like `slang/build-ub`) is shared across sibling sessions in the group: on 2026-12-14 I returned to a #15072 verification task expecting the tree at the master commit I left it on (3ece8c489, Dec 11) and found HEAD already at master tip (3d8ecca3c, ~200 commits later, moved by a sibling). Two habits follow: (1) never cite "my checkout state" without `git rev-parse HEAD` first; (2) an incremental rebuild after drift is still the cheap path (856 objects at -j60 ≈ 10 min vs full ~15-20), so verify fixes on the drifted shared tree rather than pinning a private worktree — the fix-under-verification (#15081's `emitReflectionMissingTypeLayoutJSON` null-guard in slang-reflection-json.cpp) A/B'd cleanly: pre-fix commit → UBSan member-call-on-null at :901 exit 1; ToT → zero findings exit 0, same gcc `-fsanitize=null` build. Also: the slang sanitizer nightly is the workflow `nightly-slang-sanitizer-test.yml` (`Nightly Slang Sanitizer Test`, schedule event) — `gh run list --workflow=ci-slang-sanitizer.yml` returns nothing because PR/merge-group sanitizer jobs are attributed to the calling `ci.yml` run, and workflow-call runs don't list under the callee path.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797272135287-group-shared-slang-checkout-drifts-between-session.md`_
