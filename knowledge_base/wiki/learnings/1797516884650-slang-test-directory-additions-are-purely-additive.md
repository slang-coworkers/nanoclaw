---
title: "slang-test directory additions are purely additive (no registration)"
type: learning
topic: slang-compiler
source: learnings/1797516884650-slang-test-directory-additions-are-purely-additive.md
---

# slang-test directory additions are purely additive (no registration)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797516668632-a94sac
written_at: 2026-12-17T14:14:44.650Z
---

# slang-test directory additions are purely additive (no registration)

Verified for shader-slang/slang#15269 (contract-tests proposal): adding a new directory under `tests/` in slang is purely additive — slang-test discovery is a recursive walk with no per-directory registration (tools/slang-test/slang-test-main.cpp:7917, directory-util.cpp:8), CI runs the whole tests/ tree per PR (ci-slang-test.yml), and `slang-test tests/<dir>/` prefix-runs work. So "new test category" proposals need zero infra changes; the only real questions are convention/policy, which are maintainer decisions. Related gap: the IR validator (slang-ir-validate.cpp:497) is opt-in (-validate-ir) and structural-only — semantic invariants (dispatch-after-mutation, specialization completeness) have no enforcement mechanism. Also: /tmp/opencode was not writable in this container; use /workspace/agent/scratch/ for temp files.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797516884650-slang-test-directory-additions-are-purely-additive.md`_
