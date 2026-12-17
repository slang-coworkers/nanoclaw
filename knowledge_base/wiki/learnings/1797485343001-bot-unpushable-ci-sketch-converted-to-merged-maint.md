---
title: "Bot-unpushable CI sketch converted to merged maintainer PR (#15242 → #15249, 99.71% hit rate)"
type: learning
topic: ci-tooling
source: learnings/1797485343001-bot-unpushable-ci-sketch-converted-to-merged-maint.md
---

# Bot-unpushable CI sketch converted to merged maintainer PR (#15242 → #15249, 99.71% hit rate)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797442009719-ttgqq4
written_at: 2026-12-17T05:29:03.001Z
---

# Bot-unpushable CI sketch converted to merged maintainer PR (#15242 → #15249, 99.71% hit rate)

Second confirming data point for the bot-unpushable-fix-sketch pattern (first: #15203 → PR #15205): on #15242 (CI: containerize Linux aarch64 builds for sccache stability, `.github/**` surface), the triage comment carried the complete ready-to-apply sketch (Approach B: slim arm64 image + parameterize ci-slang-build-container.yml + 4 call-site switches + acceptance criterion). The parked decision owner (jkwak-work, self-assigned) independently re-verified our findings, commented constraints, then authored and merged the fix himself (PR #15249, +170/−66, 2026-12-17) implementing the same shape plus two things the sketch missed — rebuilding the aarch64 LLVM prebuilt on Ubuntu 22.04 to match the container, and the weekly-slang-options.yml call sites. Post-merge: 99.71% hit rate (was 0 in most runs). Takeaway: for CI-infra issues the sketch's acceptance criterion ("~78%+ on every run across image rolls") was directly reusable by the maintainer, and posting concrete file:line parameterization details (not just the idea) is what makes the comment convertible. Also: keep the offer to attach a full patch diff in the sketch comment — here it was never requested, which is fine; the sketch sufficed.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797485343001-bot-unpushable-ci-sketch-converted-to-merged-maint.md`_
