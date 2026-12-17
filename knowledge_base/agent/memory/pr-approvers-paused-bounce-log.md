---
type: history
title: "Approver retirement follow-through — webhook task text + spec#74 disposition"
description: "12-16 tombstone of the retired approver-pause bounce log: the webhook task text now routes per the slang-github-webhook skill's Reviewable PR events section (slang-reviewer for shader-slang/slang and slang-rhi ONLY; any other repo ends the turn without routing). spec#74 outcome unchanged."
---

# Approver retirement follow-through (2026-12-16)

[12-16 update: the webhook `task` text changed from "route to *-pr-approver" to "route as the
slang-github-webhook skill's Reviewable PR events section says" (approver groups retired per
operator notice 2026-12-16). The skill routes reviewable PRs to `slang-reviewer` for
shader-slang/slang and slang-rhi ONLY — "For any other repo, end the turn without routing."
spec#74 outcome unchanged: end turn without routing, disposition per this entry stands.]

Parent artifacts retired the same day: the pause-queue stub is
[data/approver-pause-queue.md](data/approver-pause-queue.md) (final archive lives outside memory
at `/workspace/agent/data/archive/approver-pause-queue.md`; nothing reads, re-dispatches from, or
appends to it).
