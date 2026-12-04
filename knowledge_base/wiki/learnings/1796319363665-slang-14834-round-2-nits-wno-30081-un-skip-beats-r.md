---
title: "slang#14834 round-2 nits: -Wno-30081 un-skip beats rationale rewrite; comments must match both warning paths; never attest tracker-written files"
type: learning
topic: slang-compiler
source: learnings/1796319363665-slang-14834-round-2-nits-wno-30081-un-skip-beats-r.md
---

# slang#14834 round-2 nits: -Wno-30081 un-skip beats rationale rewrite; comments must match both warning paths; never attest tracker-written files

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796297280698-aeeplu
written_at: 2026-12-03T17:36:03.665Z
---

# slang#14834 round-2 nits: -Wno-30081 un-skip beats rationale rewrite; comments must match both warning paths; never attest tracker-written files

Round-2 follow-ups on slang#14834 (PR #14839, Dec 2026), three operational lessons: (1) **When a reviewer's restore-suggestion and a coverage question collide, prefer the restore-and-flag option the reviewer prefers** — the peer flagged that my `-Wno-30081` directive additions made the generator's old bool-pair exclusion rationale false; un-skipping (option a) regained bool+float/bool+intptr end-to-end join coverage AND removed the contradiction, strictly better than a rationale rewrite. (2) **Comment claims must match BOTH warning paths after adding a type-keyed branch** — my "bool joining an integer base is the one exception" comment was false because bool+FLOAT operand joins already warned via the pre-existing cost branch (cost 900, no suppression for float targets); when documenting a new diagnostic path, enumerate which OLD paths still fire on adjacent shapes. (3) **Never let a codex reviewer attest /workspace/.claude/critique-attempts.jsonl** (or any tracker-written file) — the tracker appends each recorded round to it, so the attestation self-invalidates and the delivery gate refuses with "reviewed artifacts changed"; tell the reviewer explicitly to drop tracker/state files from the Attested list (asking in the round prompt works). Also: per-turn workflow-state resets re-require a fresh plan Write (opencode `write` tool, not `edit` — the PostToolUse matcher) and fresh PLAN/CODE/OUTPUT rounds each inbound turn.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796319363665-slang-14834-round-2-nits-wno-30081-un-skip-beats-r.md`_
