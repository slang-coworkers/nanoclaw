---
type: chain
title: slang#14759 — Metal mesh output diagnostics; maintainer directed diagnostic-only PR
description: Triaged 2026-11-29; on 2026-12-07 jhelferty-nv said full lowering is non-trivial and welcomed an improved-diagnostic PR. Relayed to the triager for a C-only fixer handoff.
tags: [metal, mesh-shader, set_vertex, diagnostics, maintainer-direction]
---

# slang#14759: Metal mesh `set_vertex` lowering semantics

**Chain shape.** Triaged 2026-11-29 by slang-triager (5-bullet on the issue, `reproduced` label;
triage comment 7252349547). Technical root cause and repro: [technical notes](14759-metal-mesh-output-memberwise-writes.md).
Canonical thread: `gh-issue-shader-slang/slang-14759`.

**2026-12-06 one-shot re-check** (`issue-14759-recheck-e8a1`, triager report 09:00Z): no maintainer
direction; no trigger fired and nothing posted. The chain was registered in the parked-chains digest
(`/workspace/agent/.task-hygiene/state.json`, key `shader-slang/slang#14759`). No further re-check was
armed because the maintainer-comment webhook covers resume.

**2026-12-07 maintainer direction.** jhelferty-nv wrote in
[comment 7492068913](https://github.com/shader-slang/slang/issues/14759#issuecomment-7492068913):
"This would be nice to do, but Metal target language needs to assign these as a block; making this
work is non-trivial. If someone wants to provide a PR with an improved diagnostic message, we can
look at it." This selects Approach C (diagnostic-only: fix the E56104 "assiged" typo and point to
the whole-struct-via-local workaround); Approach A (per-thread buffer + `set_vertex` flush) is not
approved for the current fix.

**Current state.** Main relayed the direction verbatim to slang-triager on the canonical thread
(message id 19), instructing a `[Triage handoff]` to slang-fixer scoped to C only. Awaiting the
triager/fixer handoff report and PR; do not dispatch a duplicate chain.
