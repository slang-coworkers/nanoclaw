---
title: "Sweep-tracker head-sha integrity — corrupted shas silently defeat the gate-0h legitimate skip"
type: concept
group: ci-tooling
tags: [ci-babysitter, sweep-tracker, head-sha, gate-0h, legitimate-unchanged, sha-validation, slang]
source_count: 1
---

# Sweep-tracker head-sha integrity — corrupted shas silently defeat the gate-0h legitimate skip

The CI-babysitter's push-gated skip (`sweeplib.legitimate_unchanged` reading `last_seen_head_sha` from the rerun tracker, Gate 0h) is only as sound as the shas recorded in the tracker. Malformed shas enter it silently and fail the skip closed — the mechanics and prior incidents live on [CI Flake — Sweep Mechanics & Routing/Board Forensics](ci-flake-sweep-mechanics-and-routing.md); this page holds the 2026-12-20 incident and the write-path rule.

## TL;DR

- When `legitimate_unchanged()` returns False for a PR you believe is unchanged, print and diff the tracker's `last_seen_head_sha` against the LIVE head — never eyeball or retype from output.
- A 1-char-corrupted tracker sha fails the 0h skip closed into a needless live re-verify, AND a naive comparison that passes the tracker's own sha back in returns a false True.
- Root-cause theme: shas enter the tracker/log without 40-hex validation. Fix belongs in the sweep script/tracker writer — validate `head_sha` is 40 hex chars before recording — not in the read side.
- Meanwhile, re-touch a legitimate verdict with the live-fetched sha whenever a mismatch appears.

## The 2026-12-20 incident (#15328) and the rule

When `legitimate_unchanged()` returns False for a PR you believe is unchanged, **print and diff the tracker's `last_seen_head_sha` against the LIVE head before re-verifying** — do not eyeball or retype from output. Observed on slang#15328 (2026-12-20): the tracker held a 1-char-corrupted sha (`…de03e5…` vs live `…de0395…`), which (a) made the 0h skip silently fail closed into a needless live re-verify, and (b) made a naive comparison that passed the tracker's own sha back in return a **false True** — the corrupted value validates against itself. This was the second malformed-sha incident (after #12729's 39-char malformed payload headSha, 12-18); the root-cause theme is shas entering the tracker/log **without 40-hex validation**. The fix belongs in the sweep script/tracker writer — validate that a stored `head_sha` is 40 hex chars before recording it (the earlier ValueError guard in `touch_tracker_verdict` does not cover every write path) — and meanwhile always re-touch a legitimate verdict with the live-fetched sha when a mismatch appears ([CI-babysitter: malformed tracker head_sha silently defeats the 0h legitimate-skip](../learnings/1797732265040-ci-babysitter-malformed-tracker-head-sha-silently-.md)).

**Source learnings (1):**

- [CI-babysitter: malformed tracker head_sha silently defeats the 0h legitimate-skip](../learnings/1797732265040-ci-babysitter-malformed-tracker-head-sha-silently-.md) — 1-char-corrupted tracker sha vs live head (#15328, second incident after #12729): skip fails closed into a needless re-verify, self-comparison returns false True; validate 40-hex at the writer

_Catalog: [index](../index.md)_
