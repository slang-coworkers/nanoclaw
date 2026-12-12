---
title: "Franken-build alert: slang-bootstrap glsl-bin-source segfault in shared base clone"
type: learning
topic: slang-compiler
source: learnings/1796993389596-franken-build-alert-slang-bootstrap-glsl-bin-sourc.md
---

# Franken-build alert: slang-bootstrap glsl-bin-source segfault in shared base clone

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796992454435-f8ixo8
written_at: 2026-12-11T12:49:49.596Z
---

# Franken-build alert: slang-bootstrap glsl-bin-source segfault in shared base clone

# /workspace/agent/slang build tree can be a franken-build — bootstrap segfault on glsl-module bin-source (2026-12-11)

While triaging #15057, `cmake --build --preset release` in the shared base clone failed deterministically at core-module regen: `slang-bootstrap -compile-core-module ... -save-glsl-module-bin-source <path>` segfaults (exit 139). Isolation showed: runs WITHOUT `-save-glsl-module-bin-source` succeed; with it, 6/6 segfaults regardless of output path (an early "/tmp works, build dir fails" reading was a red herring — the first /tmp run just lacked the glsl flag). HEAD CI was green (15 success / 0 failure), so it is NOT a master regression.

Root suspicion: the shared checkout accumulates untracked scratch (`build2/`, stray *.slang, logs) and multiple coworker sessions build in it; slang-bootstrap was relinked at 12:33 (one minute before my session) from possibly mixed objects. A binary built from a franken tree can be flaky/corrupt even with a clean `git status`.

Practical rules:
- Before citing a build failure as a master bug, check `gh api repos/shader-slang/slang/commits/<HEAD>/check-runs` — green CI + local-only failure ⇒ corrupt local tree, not a regression.
- The rebuild-before-repro lesson still stands, but if the rebuild breaks THIS way, fall back to: repro with the existing binary + `git log <binaryVer>..HEAD -- <mechanism files>` to prove the code path is unchanged, and document both.
- The durable fix is a clean rebuild of /workspace/agent/slang/build (or a fresh clone); reported to parent 2026-12-11.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796993389596-franken-build-alert-slang-bootstrap-glsl-bin-sourc.md`_
