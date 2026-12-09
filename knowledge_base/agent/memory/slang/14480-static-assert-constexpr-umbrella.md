---
type: chain
title: "slang#14480 — [Constant folding] static_assert/constexpr umbrella"
description: Sub-umbrella of #14473 (parent) tracking compile-time evaluation for static_assert and constexpr; sibling #14478. Triaged 2026-11-17; parked awaiting maintainer direction on decomposition — no bot fix chains until direction lands.
tags: [slang, constant-folding, static-assert, constexpr, umbrella, parked]
---

# slang#14480 — static_assert/constexpr constant-folding umbrella

- **What:** umbrella issue for compile-time `static_assert` + `constexpr` support; parent #14473, sibling #14478.
- **2026-11-17:** slang-triager posted the triage 5-bullet (the issue's only comment). Verdict: needs maintainer direction on how to decompose/seed child issues before any fix work.
- **2026-11-24 04:01Z:** one-shot re-check (triager) — **no change.** Verified live: issue open, 1 comment (the bot triage), body unedited, no new cross-refs. Parked-chain policy → nothing posted, nothing dispatched.
- **2026-12-08 04:00Z:** r1 one-shot re-check (Main) — **no new trigger.** Issue open, body still has no task list, and the only comment remains the 11-17 bot triage. The sub-issue timeline/API shows #8620, #13155, #6136 and #10617 were all attached by the maintainer on 2026-11-13, before the triage; they are baseline links, not newly seeded work. No new cross-refs or sub-issue events since parking, so nothing posted/dispatched and no successor one-shot scheduled.
- **Resume triggers** (any one): a maintainer comment on #14480; a task list added to the body; child issues seeded referencing it. On a trigger → dispatch slang-triager on thread `gh-issue-shader-slang/slang-14480` quoting the maintainer's words verbatim + link.
- **Re-chase:** r1 scheduled (`rechase-slang-14480-r1-04ef`, fires 2026-12-08 04:00Z); cap 3 via task-hygiene, then weekly parked-chains digest.
- Detail lives in the triager's own store (`memory/issues/14480.md` in the slang-triager group).
