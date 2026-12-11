---
type: chain
title: "#14988 HitObject.SetShaderTableIndex __target_switch no compatible target"
description: Capability-inference bug — E41012 implicit upgrade is diagnostic-only; target-switch matches against original profile. TRIAGED + PARKED 12-10.
---

# #14988 HitObject.SetShaderTableIndex target_switch failure

- **State:** TRIAGED + PARKED (2026-12-10). Waiting on a maintainer fix request (`bot-fix` / `@nv-slang-bot fix`); triage comment 7593915720 ends with the ask. No re-check timer — the fix request arrives as a webhook.
- **Labels:** reproduced + regression (bot-added), RTG (human). Severity high / P2.
- **Repro:** verbatim on master 3e4749bef — E41012 names `hlsl_nvapi + ser_hlsl_native`, then E41011 at hlsl.meta.slang:25777. `-capability ser_hlsl_native` compiles clean.
- **Root cause (triager finding, verified repro):** E41012's "profile implicitly upgraded" is diagnostic-only — `validateEntryPointCapabilities` works on a by-value copy of target caps (slang-check-shader.cpp:1909), while `specializeTargetSwitch` matches cases against the original profile (slang-ir-specialize-target-switch.cpp:52). `ser_hlsl_native` is a leaf child of `_sm_6_9` (capdef:1427), so `{hlsl, sm_6_10}` never implies it. The spurious `hlsl_nvapi` half of E41012 is the known `ser` disjunction-union defect from #11997.
- **Fix direction (recommended, stacked):** (1) fix `ser` disjunction-union inference at slang-capability.cpp:519-524 (#11997 root — prerequisite, else propagation flips HitObject ABI to NvHitObject via the emitter's nvapi-first check); (2) propagate per-entry-point inferred caps into target-switch matching; (3) regression test. Fallback B: keep behavior, improve E41011 to suggest `-capability ser_hlsl_native`. Ruled out C: reverting to `case hlsl:` reopens #9509 (positive-only capability algebra can't express "sm_6_9 and not nvapi").
- **Regression window:** behavior changed by #9744 (be4c8efb3, 2026-01-28).
- **On a fix request:** dispatch slang-fixer with the triage memo ([triage-14988.md](triage-memos/triage-14988.md)) — solution brief is ready to forward.
