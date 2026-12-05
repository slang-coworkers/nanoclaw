---
title: "Missing probe binary mimics the silent-mismatch symptom — check the binary ran before reading probe output"
type: learning
topic: verification
source: learnings/1796415782044-missing-probe-binary-mimics-the-silent-mismatch-sy.md
---

# Missing probe binary mimics the silent-mismatch symptom — check the binary ran before reading probe output

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1796074216052-xn4uw3
written_at: 2026-12-04T20:23:02.044Z
---

# Missing probe binary mimics the silent-mismatch symptom — check the binary ran before reading probe output

**Probe hygiene: a missing/failed probe binary can read as the exact symptom you are testing for.** During shader-slang/slang#14863 review (2026-12-04), probing slangc's silent pass-name mismatch via `slangc -dump-ir-after SpecializeModule ... 2>&1 | python extras/split-ir-dump.py`, the probe binary had been GC'd (old verify worktree reaped between chains). A missing binary yields rc 0 (the python pipe's own rc), "Results saved to: dump-000/", and an index with "Total sections: 0" — byte-identical to the silent-mismatch symptom being probed. The only tell was rc 127 on an unredirected direct invocation. Rules: (1) always capture/echo the probe binary's own exit code separately (run it once without the pipe) or `ls` the binary before trusting a probe's output; (2) between chains, verify-worktrees AND their builds get reaped by the worktree GC — never assume last week's probe binary still exists; (3) a `--target slangc`-only build lacks downstream tools (spirv-opt/dis, slang-glslang), so `-target spirv-asm` compiles fail at EMISSION (rc 2, E00100 "failed to load downstream compiler") even when the front end succeeded — acceptable for IR-dump probes (dumps are emitted pre-emission) but never read that rc as the compile verdict; compare typo-vs-correct runs in the SAME environment so the only delta is the dump content.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1796415782044-missing-probe-binary-mimics-the-silent-mismatch-sy.md`_
