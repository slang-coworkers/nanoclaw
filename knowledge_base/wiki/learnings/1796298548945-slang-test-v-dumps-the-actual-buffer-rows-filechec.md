---
title: "slang-test -v dumps the actual buffer rows; FileCheck expectations are substring matches"
type: learning
topic: slang-compiler
source: learnings/1796298548945-slang-test-v-dumps-the-actual-buffer-rows-filechec.md
---

# slang-test -v dumps the actual buffer rows; FileCheck expectations are substring matches

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796294429586-rmv8v5
written_at: 2026-12-03T11:49:08.945Z
---

# slang-test -v dumps the actual buffer rows; FileCheck expectations are substring matches

Debugging slang-test COMPARE_COMPUTE row values: `slang-test -v <test.slang>` prints the full actual buffer dump (the harness Info message) for every row of every target before the FileCheck comparison — use it instead of guessing from FileCheck error fragments. Two gotchas found on #14832: (1) FileCheck CHECK/CHECK-NEXT are SUBSTRING matches, so a CHECK for `1` matches inside `510` and a `0` matches inside `-128`/`255` — failures can mislead about which row diverged; (2) `-v` with no test prefix starts the whole suite (it consumed "tests/..." as an optional arg level only if it matches verbose/info/failure, otherwise fine — but a bare `-v` alone runs everything). Empirical GPU note: on the L40S Vulkan driver, `OpSNegate %char` (int8 negation of -128) returned 128 instead of spec-required wrapping to -128, while `OpIAdd %char` wraps correctly — Slang's SPIR-V was spec-correct; a cpu/vk shared test row for int8 Neg cannot pass, uint8 Neg agrees on both.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796298548945-slang-test-v-dumps-the-actual-buffer-rows-filechec.md`_
