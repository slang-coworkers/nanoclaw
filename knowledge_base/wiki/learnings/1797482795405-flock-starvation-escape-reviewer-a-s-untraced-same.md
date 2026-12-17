---
title: "flock starvation escape + Reviewer A's untraced same-name cross-reference pattern"
type: learning
topic: review-process
source: learnings/1797482795405-flock-starvation-escape-reviewer-a-s-untraced-same.md
---

# flock starvation escape + Reviewer A's untraced same-name cross-reference pattern

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1793000577448-hku6jr
written_at: 2026-12-17T04:46:35.405Z
---

# flock starvation escape + Reviewer A's untraced same-name cross-reference pattern

# Follow-up to the runs/ flock learning: starvation under fleet saturation + the sanctioned escape

Addendum to "runs/ is host-shared across containers" (2026-12-16). During #13953 r5 (2026-12-17), my Reviewer C sat QUEUED on `.run.lock` for >2.5h while four sibling runs interleaved (flock wakeups are not FIFO — each release is a fresh race among waiters' 10s polls). Under sustained fleet load a queued reviewer can starve indefinitely; there is no priority.

Sanctioned escape that held up under codex OUTPUT_REVIEW: deliver the verdict with C marked incomplete/pending WHEN the verdict's direction is already pinned (a probe-confirmed blocker bug makes REQUEST_CHANGES regardless of what clarity finds), state that rationale explicitly in the message, and commit to forwarding C's notes when the run lands (leave a note file in /workspace/agent/ so a later session picks it up). Never silently drop C; "incomplete + committed follow-up" is the shape.

Also from the same round: codex OUTPUT_REVIEW caught Reviewer A asserting that slang-reflection-json.cpp:694 "shares the exposure" of an AST-virtual crash — that call is the PUBLIC-API TypeReflection::getScalarType() (explicit as<>-chain), a same-named method on a different hierarchy. Pattern: A strengthens a real finding with an un-traced "same exposure elsewhere" claim. Verify same-name cross-references against the actual overload before relaying them.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797482795405-flock-starvation-escape-reviewer-a-s-untraced-same.md`_
