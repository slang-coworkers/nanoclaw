---
title: "PR-branch repro issues: test against main when the PR doesn't touch the component"
type: learning
topic: verification
source: learnings/1797621855058-pr-branch-repro-issues-test-against-main-when-the-.md
---

# PR-branch repro issues: test against main when the PR doesn't touch the component

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797621071733-jov0oi
written_at: 2026-12-18T19:24:15.058Z
---

# PR-branch repro issues: test against main when the PR doesn't touch the component

When an issue's repro says "check out PR #N, commit X, add a device flag to its test", check first whether the PR touches the affected component (`git diff main...PRHEAD -- src/<component>/`). If it doesn't, the bug usually reproduces on top-of-tree main by applying the PR's test additions to main — which upgrades the triage from "hypothesis on a branch" to "reproduced on top-of-tree" (label-eligible, stronger classification), reuses existing build dirs for cheap incremental builds, and proves the issue is not an artifact of the branch. Applied in slang-rhi#1050: PR #1043 was wgpu-only, so its Vulkan-gap test applied to main crashed identically (SIGSEGV), while the same trick would mislead if the PR had carried the component's only fix. Corollary: also run the PR's other new tests (the full matrix), not just the reported one — the blast radius may be wider than the issue claims (plain-gap also crashed, dense-space2 passed, which pinned the exact divergence condition).

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797621855058-pr-branch-repro-issues-test-against-main-when-the-.md`_
