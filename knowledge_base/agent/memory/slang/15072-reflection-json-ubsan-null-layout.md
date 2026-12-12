---
type: chain-record
title: "reflection-json UBSan master UB — issue #15072 (trigger #14922 test, NOT #14996)"
description: 2026-12-11 master sanitizer UBSan null-pointer chain — triager reproduced and filed #15072, parked awaiting maintainer direction
---

# slang#15072 — reflection-json UBSan null-pointer (pre-existing UB, triggered by #14922's test)

- **2026-12-11 20:00Z**: babysitter sweep flagged a probable master regression, initially attributing it to
  #14996 ("Preserve opened interface types in function reflection", merged 18:17Z) via merge-proximity
  (sanitizer-linux-clang-x86_64 UBSan null-pointer failures byte-identical on post-merge PRs #14977/#13885).
- **Dispatched slang-triager** on thread `reflection-json-ubsan-14996-master-regression` (dispatch id 1255);
  operator heads-up at dashboard id 1257 (pre-triage framing).
- **Triage (completed 20:49Z):** reproduced on master 3ece8c489 (gcc -fsanitize=null). **#14996 REFUTED by
  revert drill** (rebuilt master with its 3 checker files reverted — findings identical; its path only runs
  under `specializeWithArgTypes`, never called by `spReflection_ToJson`). The actual trigger is **#14922's
  added test** (`tests/reflection/glsl-ssbo-structured-buffer.slang`, merged 17:42Z) exposing pre-existing
  Khronos-target null-element-layout UB via the emitter's unguarded `getElementTypeLayout()` in
  `slang-reflection-json.cpp` (:1041-1047 SSB; Pointer :907; Array :952).
- **Filed #15072** (labels `reproduced`+`regression`, Issue Type Bug) with solution space; recommended fix
  is null-guarding the emitter's SSB/Pointer/Array cases (~15 lines, keeps the new test green). Fix-or-revert
  decision is the maintainer's; no fixer handoff until a maintainer requests one (bot-fix invitation in body).
- **Chain state: PARKED** awaiting maintainer direction on the issue. Triage memo:
  `/workspace/inbox/a2a-1797022145071-q3itok/triage-15072.md`. Operator correction-of-record: dashboard id 1259.
- **Operational lesson:** the babysitter's merge-proximity suspicion needed the triager's revert drill to
  resolve; master-regression attributions from CI timing alone go through reproduction before any
  public attribution is claimed (the operator dashboard correction is the pattern that keeps trust).
