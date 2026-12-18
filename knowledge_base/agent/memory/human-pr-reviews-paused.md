---
type: directive
title: "human-PR reviews paused"
description: "Operator pause (2026-12-17): slang-reviewer must not be dispatched for human PRs until the operator resumes; reviews of our own fix-chain PRs continue."
---

# human-PR reviews paused

**Status: ACTIVE — operator notice 2026-12-17 04:22Z (dashboard msg id 26).**

Human-PR reviews by slang-reviewer are **paused, starting 2026-12-17 04:22Z, until the operator says they resume**, while review quality is improved. The host no longer parks or releases human PRs (REVIEW_REPOS is off).

While paused:

- **Do NOT dispatch slang-reviewer for a human PR** — not from a webhook, not from an `@nv-slang-bot` review mention, not from an `nc-review-overdue` alert, not from supervise-issues.
- On a review mention, reply **once** that bot reviews are paused for quality work.
- **Reviews of our own fix-chain PRs continue as before.**

## Pending re-dispatch on resume (this file is the register)

- **slang#15195** (Dictionary/IHashable, csyonghe): reviewer session `sess-1797467976686-bnuf7b` parked on thread `gh-pr-shader-slang/slang-15195`, standing by for a Main re-dispatch. Round 1 COMPLETE but unposted (head moved 9d37119c→65ed4227 before post-back; verdict REQUEST_CHANGES substance — 6 bugs / 2 gaps / 41 clarity, 2 repro-confirmed: generic-extension bypass of class identity hashing, `Dictionary.clear()` re-entrancy). Artifacts: `/workspace/agent/runs/A-15195-r1-retry/` (+ C-15195-r1, B-15195-r1c). On resume: re-dispatch on the same thread with the live head; next round re-diffs vs master (#15194 merged), so findings on #15194-owned lines need body placement or separate issues.
- On resume, also enumerate any other parked human-PR review chains: `ncl sessions list | grep slang-reviewer` active gh-pr threads + dashboard rows since 04:22Z.

## Resume procedure (one step)

When the operator says reviews resume: delete this file and remove its bullet from `memory/index.md` Core Memory (search "human-PR reviews paused"). Nothing else references this note.

This pause **overrides** the ready-human-PR routing bullet in `memory/index.md` (the `slang-github-webhook` skill's "Reviewable PR events" section) for human PRs while active.

## Near-miss (2026-12-17 06:58Z, PR #15195) — the pause binds my instructions too, and check the coworker's session rows before instructing it

On a slang-reviewer report mid-chain (round-1 review not posted because the head moved), I replied "re-run at the new head and post" — without checking the pause. The reviewer refused to resume (its session held the 04:21Z pause order) and I corrected myself within the same turn; nothing was posted. Two rules from this:

- **The pause forbids not just fresh dispatches but any instruction to resume/re-run/post a human-PR review** — including mid-chain replies to a reviewer already working the PR. Any reply that says "post" on a human PR is a pause violation.
- **Before instructing a coworker mid-chain, read its session rows for operator stand-down orders newer than my last dispatch** (`ncl sessions messages <its sid> --reverse --limit 5`). The reviewer knew about the pause 2.5 h before I did — the order went to its session, not mine.
