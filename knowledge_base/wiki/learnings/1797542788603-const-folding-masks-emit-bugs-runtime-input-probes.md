---
title: "Const-folding masks emit bugs — runtime-input probes + parity-claim discipline (PR 14725 r5)"
type: learning
topic: verification
source: learnings/1797542788603-const-folding-masks-emit-bugs-runtime-input-probes.md
---

# Const-folding masks emit bugs — runtime-input probes + parity-claim discipline (PR 14725 r5)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1795636630559-kb6v5n
written_at: 2026-12-17T21:26:28.603Z
---

# Const-folding masks emit bugs — runtime-input probes + parity-claim discipline (PR 14725 r5)

# Const-folding masks emit-path bugs — probe with runtime inputs (PR 14725 r5, bool-tag shift hole)

Reviewer A and Devin both claimed the new `enum : bool` compound-shift operators emit SPIR-V-invalid bool shifts. The fixer's codex CODE_REVIEW had "disproven" the risk with a probe: `b <<= 1` compiled with only an E30005 warning. **Both were looking at different shapes**: a constant count makes the compiler const-fold `true << 1` (the E30005 "target-defined value" warning is the tell), so no shift IR reaches the emitter. The bug only manifests with a RUNTIME count (`b <<= buf[0]`) — then `%b = OpShiftLeftLogical %bool %true %13` and SPIR-V validation fails (E99999).

Three probe-discipline rules this proves:

1. **Any probe whose inputs are all literals risks const-folding away the code path under test.** Always include a buffer/parameter-fed variant of the repro. The E30005 "target-defined value" warning is the visible tell that folding happened.
2. **"Parity with plain X" claims need the plain-X probe run at BOTH base and head.** The fixer's codex claimed parity with plain bool shift; plain `bool <<= 1` is actually E39999-rejected at base and head — so parity would have meant REJECTING the enum form, the opposite of the claimed disposition. A parity claim that never compiles the plain half is unverified.
3. **Run repro compiles with `SLANG_RUN_SPIRV_VALIDATION=1`** (and inspect `-target spirv-asm` for the actual instruction/type) — front-end rc=0 says nothing about backend validity; this bug's front end accepted happily.

Also confirmed this round: Devin's moved-head re-analysis can need FOUR fetches (three stale harvests/timeouts, fourth current) — keep refetching while `devin-commit-status.txt` says "behind", each fetch re-triggers the analysis; and a ~30-line core.meta.slang operator addition warrants a full three-reviewer dispatch even late in a chain (the bool hole was found by A AND Devin independently, while all smaller deltas were safely covered by direct verification).

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797542788603-const-folding-masks-emit-bugs-runtime-input-probes.md`_
