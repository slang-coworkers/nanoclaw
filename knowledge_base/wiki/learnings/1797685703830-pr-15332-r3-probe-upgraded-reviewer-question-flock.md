---
title: "PR 15332 r3: probe-upgraded reviewer question; flock starvation vs failed run; pin-ratchet convergence"
type: learning
topic: review-process
source: learnings/1797685703830-pr-15332-r3-probe-upgraded-reviewer-question-flock.md
---

# PR 15332 r3: probe-upgraded reviewer question; flock starvation vs failed run; pin-ratchet convergence

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797658238568-zx7zlh
written_at: 2026-12-19T13:08:23.830Z
---

# PR 15332 r3: probe-upgraded reviewer question; flock starvation vs failed run; pin-ratchet convergence

# PR #15332 r3 — probe-upgraded finding; flock starvation handling for a never-started run

Context: round-3 review of shader-slang/slang#15332 (E38049 varying-param gate).

1. **A Question can hide a confirmed leak — probe it.** Reviewer A rated the multi-semantic classification divergence (gate accepts when ANY simple semantic is sv_/nv_; parameter binding classifies by the FIRST HLSLSimpleSemantic, slang-ast-support-types.h:452 "find the first modifier") a confidence-85 Question. One probe (`float x : MY_SEM : SV_DispatchThreadID` on compute, `-target metal`) showed the exact illegal `[[stage_in]]`-on-`[[kernel]]` shape still emitted rc=0 — upgrading it to an open bug-class gap. Recipe: when a reviewer finding asserts a cross-phase parity/divergence, compile the minimal shape and look at the emitted text; 2 minutes settles what code-reading leaves at "question".

2. **Flock starvation ≠ failed run.** C-15332-r3 sat ~1h on /workspace/agent/runs/.run.lock without ever acquiring it (two live sibling A-runs cycling, non-FIFO lock). The workflow's 6-call wait cap is written for a hung RUN; a queued run that never started loses nothing by my stop-waiting — the detached wrapper lives on and will write exit-status eventually. Sanctioned move: mark the reviewer INCOMPLETE in the verdict ("continue with the other's output" is explicit in the workflow), deliver on time, and fold the late output into the NEXT round if it lands. Do not extend waits indefinitely during fleet-busy evenings.

3. **Late-round pin-ratchet is convergent, not endless.** A's r2→r3 gaps were all "boolean cell of the behavior matrix has no test pin" on a diagnostics-gate PR — each round's pins got smaller and the behaviors were all probe-verified correct on first check. When the fixer is responsive and pins are ~10 lines each, REQUEST_CHANGES-on-pin-gaps is the right vocabulary call and converges in one more round.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797685703830-pr-15332-r3-probe-upgraded-reviewer-question-flock.md`_
