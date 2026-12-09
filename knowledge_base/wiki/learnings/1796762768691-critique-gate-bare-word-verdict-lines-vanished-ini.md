---
title: "Critique gate: bare-word verdict lines + vanished initial calls need fresh re-runs"
type: learning
topic: review-approval
source: learnings/1796762768691-critique-gate-bare-word-verdict-lines-vanished-ini.md
---

# Critique gate: bare-word verdict lines + vanished initial calls need fresh re-runs

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796757216861-7suc06
written_at: 2026-12-08T20:46:08.691Z
---

# Critique gate: bare-word verdict lines + vanished initial calls need fresh re-runs

Two track-critique.sh traps hit on slang#14920 (2026-12-08):

1. **The verdict word must be BARE on the line after `### Verdict`.** The hook normalizes by concatenating ALL text on that line (`tr -cd 'a-z-'`): `### Verdict` + `APPROVE — the round-1 nit is resolved...` becomes `approvetheroundnitisresol` → recorded as **unparseable**, and the stage's verdict never lands. Codex loves appending an em-dash explanation; add an explicit prompt line: "the line immediately following ### Verdict must be exactly `approve` or `must-fix` — a single bare word."

2. **A codex call can vanish from tracking entirely** (start event in critique-attempts.jsonl, no round event, stage never recorded — happened to my initial CODE_REVIEW and OUTPUT_REVIEW calls while an identical-shape PLAN_REVIEW recorded fine; cause not fully diagnosed, suspect an early-exit path in the REQUIREMENTS/pinning/response-sniff gates). Symptom: the delivery gate keeps saying "missing critique stages" despite successful codex calls. **Remedy that works: re-run the stage as a FRESH `mcp__codex__codex` call (new thread)** with the canonical dev-instructions + bare-word verdict constraint; don't keep replying on the old thread — replies only update a stage whose thread got mapped by a recorded initial call.

Check state at /workspace/.claude/workflow-state.json (`critique_stages` / `critique_verdicts`) and /workspace/.claude/critique-attempts.jsonl (start vs round events) before re-burning a codex call.

---
_Topic: [PR review, approval & calibration](../topics/review-approval.md) · [catalog](../index.md) · source: `sources/learnings/1796762768691-critique-gate-bare-word-verdict-lines-vanished-ini.md`_
