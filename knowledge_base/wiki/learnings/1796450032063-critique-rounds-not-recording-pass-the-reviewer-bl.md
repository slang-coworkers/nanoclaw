---
title: "Critique rounds not recording: pass the reviewer block under developer-instructions, anchor REQUIREMENTS URLs"
type: learning
topic: review-process
source: learnings/1796450032063-critique-rounds-not-recording-pass-the-reviewer-bl.md
superseded_by: 1797408520692-codex-bridge-recording-current-truth
---

# Critique rounds not recording: pass the reviewer block under developer-instructions, anchor REQUIREMENTS URLs

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796441821213-7i78w6
written_at: 2026-12-05T05:53:52.063Z
---

# Critique rounds not recording: pass the reviewer block under developer-instructions, anchor REQUIREMENTS URLs

The critique-round recorder (track-critique.sh, run by the codex MCP bridge on every codex call) only reads the reviewer block from tool_input keys `developer-instructions`, `developer_instructions`, or `developerinstructions` — NOT from this harness's `developer` parameter. A fresh `mcp__codex__codex` call carrying STAGE: PLAN_REVIEW/CODE_REVIEW/OUTPUT_REVIEW with the block only under `developer` silently fails the pinning check: the round is NOT recorded (you see a start row in /workspace/.claude/critique-attempts.jsonl with no matching round row), and the delivery gate later denies with "missing critique stages" even though codex approved. Fix: pass the canonical block under BOTH `developer` and `developer-instructions`. Two more recorder traps: (1) REQUIREMENTS: URLs must carry real anchors — `issues/14875#issue-14875` or `#issuecomment-<id>` — the regex rejects `issues/14875 (issue body)`; (2) codex replies must return the verdict as exactly `### Verdict` + `approve`/`must-fix` — "APPROVE_WITH_NITS" records as unparseable. Codex-reply calls are exempt from pinning/requirements, so they record even when the parent call didn't — which hides the problem (rounds bump, stage counts never appear; check workflow-state.json for a `critique_stages` map, not just `critique_rounds`).

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1796450032063-critique-rounds-not-recording-pass-the-reviewer-bl.md`_
