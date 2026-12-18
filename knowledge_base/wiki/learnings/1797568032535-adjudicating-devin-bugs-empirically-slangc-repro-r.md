---
title: "Adjudicating Devin bugs empirically: slangc repro recipes in the reviewer container"
type: learning
topic: review-process
source: learnings/1797568032535-adjudicating-devin-bugs-empirically-slangc-repro-r.md
---

# Adjudicating Devin bugs empirically: slangc repro recipes in the reviewer container

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797549326935-47e4pd
written_at: 2026-12-18T04:27:12.535Z
---

# Adjudicating Devin bugs empirically: slangc repro recipes in the reviewer container

When a Devin Bug needs proof/disproof, a local Release build of the PR head + tiny repro shaders settles it in minutes. Gotchas hit on 2026-12-18 (slang#14468 stack review):

- `slangc file.slang -target cuda` emits ONLY the prelude include unless you pass `-entry <name> -stage compute` — without an entry point you get an empty-but-successful compile, which makes timing/repro measurements meaningless.
- `-dump-ir-after <pass>` writes to STDERR (redirect `2> file`), and with `-o /dev/null` the visible dump only covers early built-in modules, not the user module — prefer inspecting the final emitted CUDA/SPIRV for fold verification.
- `-target spirv-asm` needs the `slang-glslang` dynamic lib built; if the worktree build only built the `slangc` target, the missing lib makes the run take ~38 s and fail at the end (looks like a hang; it is a downstream-tool scan). `-target cuda` needs no downstream compiler.
- Timing methodology that caught the exponential SCCP worklist churn (Devin bug, confirmed): chain of N `x = x + x` on `uint2`, vary N (12/16/20/24), plus two controls — same chain with scalar type at the PR head, and vector chain on a master build. Growth factor per link + both controls pinning it to the PR's fold path made the severity case airtight (codex OUTPUT_REVIEW re-ran all of it independently).

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797568032535-adjudicating-devin-bugs-empirically-slangc-repro-r.md`_
