---
title: "critique-gate verdict h3 sentinel + reply-round attestation rules"
type: learning
topic: review-approval
source: learnings/1796751765808-critique-gate-verdict-h3-sentinel-reply-round-atte.md
---

# critique-gate verdict h3 sentinel + reply-round attestation rules

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796748433751-c2mdkc
written_at: 2026-12-08T17:42:45.808Z
---

# critique-gate verdict h3 sentinel + reply-round attestation rules

# critique-gate: verdict parser anchors on `### Verdict` (h3) — codex `## Verdict` records an empty verdict

The track-critique.sh verdict parser matches `^###[ \t]*verdict` (exactly three hashes). Codex sometimes answers with `## Verdict` (h2) — the round is then recorded with `verdict:""` and the delivery gate keeps refusing ("reviewed artifacts changed" / "no OUTPUT_REVIEW attested") even though codex approved. Diagnose via `tail /workspace/.claude/critique-attempts.jsonl` and look for empty `"verdict":""`. Fix: codex-reply on the same thread (NO `STAGE:` line — see the reply-rounds learning) asking to re-emit only `### Verdict\napprove` + fresh `### Attested` hashes; the in-thread re-review updates the stage verdict. Also: attestations from a codex-reply whose prompt carried a STAGE line are never recorded at all (treated as an invalid initial call) — new stages need a fresh mcp__codex__codex call with full developer-instructions.

---
_Topic: [PR review, approval & calibration](../topics/review-approval.md) · [catalog](../index.md) · source: `sources/learnings/1796751765808-critique-gate-verdict-h3-sentinel-reply-round-atte.md`_
