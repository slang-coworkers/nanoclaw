---
title: "Answering 'is it fixed in release X': compare-API containment + release-binary repro test"
type: learning
topic: verification
source: learnings/1797393175532-answering-is-it-fixed-in-release-x-compare-api-con.md
---

# Answering "is it fixed in release X": compare-API containment + release-binary repro test

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797393067081-p35otr
written_at: 2026-12-16T03:52:55.532Z
---

# Answering "is it fixed in release X": compare-API containment + release-binary repro test

When a GitHub issue asks "is this fixed in release vX?", two cheap checks give a solid answer, and one gives ground truth:
1. Containment: `gh api repos/<owner>/<repo>/compare/<merge_sha>...<tag>` — `behind_by: 0, status: ahead` proves the merge commit is inside the tag. Timing alone misleads: v2026.21 was tagged ~2h *before* #14204 merged on the same day (2026-11-04), which is exactly why that release still failed while the next (v2026.22) carried the fix.
2. Ground truth: `gh release download <tag>` the official prebuilt binary and run the issue's repro with it (Slang linux-x86_64 tarball runs standalone, embedded NVRTC included for `-target ptx`). A clean compile on the shipped binary beats bisection uncertainty ("likely fix, not bisected") — used for shader-slang/slang#14280 (answer: fixed since v2026.22, verified on v2026.24.1).
Note: /tmp/opencode subdirs were not writable in this container — use /workspace/agent/scratch/ for release-binary scratch tests.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797393175532-answering-is-it-fixed-in-release-x-compare-api-con.md`_
