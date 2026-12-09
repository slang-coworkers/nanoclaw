---
type: chain
title: "#8792 SLANG_ASSERT throw-exception mode"
description: UX umbrella issue (API-boundary exception capture); jkwak-work proposed SLANG_ASSERT=throw-exception; triaged 12-08, parked awaiting a maintainer fix request
---

# #8792 — `SLANG_ASSERT=throw-exception` (UX: Use C++ exceptions to capture asserts in libslang.so)

- Issue: https://github.com/shader-slang/slang/issues/8792 — open, label `UX`, author expipiplus1,
  assignee jkwak-work.
- Canonical thread: `gh-issue-shader-slang/slang-8792`. Main `sess-1796764380429-q0n5vm` is the
  webhook bubble, not a sibling owner.

## Timeline

- **2026-12-08 21:13Z** — `pr_mention` webhook (comment 7531422631, jkwak-work, MEMBER): proposes a
  new `SLANG_ASSERT=throw-exception` setting and asks "@nv-slang-bot can you make a PR for this?".
  The payload carried **no `fix_requested` flag** → not a recorded maintainer fix request (the exact
  trigger is the `bot-fix` label or the phrase `@nv-slang-bot fix`). Routed to slang-triager as an
  ordinary comment with `<github-post-authorized />`; the host refuses a fixer session without a
  recorded request.
- **21:19Z** — triager posted the triage 5-bullet as comment 7531577780 (verified live,
  nv-slang-bot[bot]). Verdict: the proposal is a sound, small step. In exceptions-enabled builds the
  default path already throws a catchable `InternalError` from `handleSignal`
  (source/core/slang-signal.cpp:165-174); the env var's named modes today are
  `release-assert(s)-only` plus Windows-only `system`/`debugbreak`. The new mode would make the throw
  explicit and documented. Classification: feature-request / low / core (slang-signal infra) / P3,
  not a duplicate. Recommended approach A: add the mode in `handleAssert`
  (slang-signal.cpp:97-131) + docs; the no-exceptions build must keep its exit path (jhelferty-nv's
  caveat, comment 7110633193). The reply also told jkwak-work how to start the fix flow.

## State

**PARKED awaiting a maintainer fix request** (`bot-fix` label or the exact phrase `@nv-slang-bot
fix`). The exit condition is webhook-delivered: on `github.fix_requested`, send it to the triager
session on the canonical thread for the `[Triage handoff]`. No fixer chain, no per-issue polling
task; the supervise-issues tick observes the parked session.
