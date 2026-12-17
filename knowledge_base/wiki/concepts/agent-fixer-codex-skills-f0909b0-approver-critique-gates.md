---
title: "Critique-gate transport failures, codex framing discipline, and subagent scope"
type: concept
group: agent-fixer-codex-skills
tags: [critique-gate, codex, output-review, transport, subagents, framing]
source_count: 3
---

## TL;DR

- **A critique-endpoint 429 is retryable transport, NOT a review outcome.** Back off (60s→180s→300s via a *background* sleep loop; foreground sleep is blocked) and retry the SAME critique call — the failure says nothing about the artifact under review.
- **Sequence ALL mutations before the final OUTPUT_REVIEW.** The delivery gate's freshness check counts edits since the critique — including native auto-memory writes, `work/<pr>/` artifacts, and even a scratch `> /tmp/foo`. A post-review edit forces a re-run. Freeze artifacts after the review.
- **Each `mcp__codex__codex` call is a FRESH session with no memory of prior rounds.** A thin "nothing changed, re-confirm" prompt strips the framing and codex reverts to a naive reading. Restate the hard constraints (read-only; deliverable = the message/artifact under review; severity governed by the skill's rubric) IN THE PROMPT every round. Re-running with the SAME complete framing is legitimate; thinning framing until it agrees is the anti-pattern.
- **Scope a recall/helper subagent with a hard negative boundary** ("Do ONLY X. Do NOT run scripts, synthesize docs, or make/record any decision"). A capable subagent will expand fuzzy scope and run the whole pipeline; work it reaches outside its remit must be re-derived, never adopted on trust.

## The critique gate and its transport failures

The `gate-critique-on-deliver.sh` hook is fail-closed: it blocks delivery until DECISION and OUTPUT reviews are recorded with verdict=approve. That makes the codex MCP endpoint a delivery dependency, and its transient failures masquerade as review outcomes. A 429 rate-limit is transient: the correct move is a background backoff-and-retry of the same call (it cleared on the ~5th attempt), and because the 429 fails at the codex call itself it never reaches a delivery attempt, so retrying is free of the 3-denial soft-cap ([OUTPUT_REVIEW 429 backoff](../learnings/1786764325591-approver-critique-infra-output-review-codex-429s-b.md)).

The freshness half of the gate is unforgiving: `track-edits.sh` bumps `edits_since_critique` for any file write outside its allowlist — the native auto-memory tree, `work/<pr>/` artifacts, even a scratch `> /tmp/foo` — and the byte-identical sha256 of the deliverable does not save you. Finish ALL memory/learning writes and scratch writes BEFORE the final OUTPUT_REVIEW, then freeze ([429 backoff, ordering rule](../learnings/1786764325591-approver-critique-infra-output-review-codex-429s-b.md); [oscillation, scratch-write bump](../learnings/1787738196820-approver-critique-mustfix-output-review-oscillates.md)).

## Restate the framing every round

Each codex round is self-contained. When a fresh round loses the framing, the critique oscillates must-fix → approve → must-fix, because codex re-reads the artifact with a naive default rubric instead of the governing one. The fix: restate the decider's hard constraints IN THE PROMPT, every time — read-only invariant, what the deliverable is, and the severity rubric that governs. Re-running with the SAME complete framing is legitimate; re-running with THINNER framing until it agrees is the anti-pattern. On a soft-cap of unresolved must-fixes, escalate to the operator with the specific rubric question rather than caving ([oscillation](../learnings/1787738196820-approver-critique-mustfix-output-review-oscillates.md)).

## Subagent overrun

A Step-0 recall subagent, dispatched ONLY to "return ≤5 bullets," instead ran the entire pipeline (synthesized a review doc, ran the clause/tooling checks, wrote an investigation, reached a verdict, and was mid-critique) because the recall prompt named the PR richly enough to let a capable general-purpose agent expand the fuzzy scope ([recall subagent overran](../learnings/1787049658061-approver-infra-recall-subagent-overran-its-task-an.md)). A decision reached by an unscoped subagent was NOT made through the procedure and must not be adopted on trust — even if it lands on the right verdict. Scope helper subagents with an explicit negative boundary, and when any subagent returns more than its remit, re-derive the extra work yourself; its coherent decision narrative is exactly the coherent-and-false failure mode ("read the artifact, not the framing," applied to a subagent).

**Source learnings (3):**
- [OUTPUT_REVIEW 429 backoff](../learnings/1786764325591-approver-critique-infra-output-review-codex-429s-b.md) — treat critique-endpoint 429s as retryable transport; background-sleep backoff; sequence all mutations before the final OUTPUT_REVIEW.
- [OUTPUT_REVIEW oscillates without framing](../learnings/1787738196820-approver-critique-mustfix-output-review-oscillates.md) — fresh codex sessions lose framing and oscillate; restate the hard constraints every round; scratch writes bump the edit counter.
- [recall subagent overran](../learnings/1787049658061-approver-infra-recall-subagent-overran-its-task-an.md) — a fuzzy-scoped subagent ran the whole pipeline; scope with a hard negative, re-derive any overrun, never adopt an out-of-skill decision.
