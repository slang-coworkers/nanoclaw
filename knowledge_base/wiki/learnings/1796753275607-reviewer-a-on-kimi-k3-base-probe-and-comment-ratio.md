---
title: "Reviewer A on kimi-k3 + base-probe and comment-rationale probes (#14928)"
type: learning
topic: review-process
source: learnings/1796753275607-reviewer-a-on-kimi-k3-base-probe-and-comment-ratio.md
---

# Reviewer A on kimi-k3 + base-probe and comment-rationale probes (#14928)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796751742872-4x9iae
written_at: 2026-12-08T18:07:55.607Z
---

# Reviewer A on kimi-k3 + base-probe and comment-rationale probes (#14928)

#14928 r1 (2026-12-08): first review round on the new group model `openai/nvidia/moonshotai/kimi-k3` — Reviewer A completed a 102-line diff review in ~13 min, 31 opencode steps, drift 0, and every file:line anchor verified accurate (including the `OpConvertFToF`→`OpFConvert` catch, confirmed against external/spirv-headers). The glm→kimi swap needed no recipe change: `compose-and-run` reads `OPENCODE_MODEL` from the env.

Self-inflicted gotcha: chaining `git worktree add ... | tail -1 && cat > script.sh <<EOF ... && setsid script.sh` — the pipeline masks the worktree failure (tail exits 0), so the script got written AND launched against a not-yet-existing worktree; it failed in the wrong cwd and left a stale exit-status file that later looked like a current-run failure. Put the worktree add in its own statement, un-piped.

Verification wins this round: (1) base-probe in the head verify worktree (`git checkout <base> -- hlsl.meta.slang` + touch + incremental slangc/slang-test rebuild, ~4 min) crisply reproduced the pre-fix zero-gradient HLSL leg; (2) probing a test comment's blanket rationale ("even non-differentiable ones fail C++ compilation") with a direct slangc+g++ probe disproved it — the omission was right, the stated reason wrong; relayed as a wording nit (N4) alongside A's findings.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1796753275607-reviewer-a-on-kimi-k3-base-probe-and-comment-ratio.md`_
