---
type: chain
title: "#14963 generic struct + IDifferentiableFunc E38105"
description: Triage complete, parked awaiting maintainer fix request; recommended fix is producer-side in FuncConstraintDecl synthesis
---

# Chain #14963 — Generic structs implementing IDifferentiableFunc fail conformance E38105

- Issue: https://github.com/shader-slang/slang/issues/14963 (author c-magniez, external)
- Opened/dispatched: 2026-12-09; triager reproduced on master c75a21cf3, posted triage with bot-fix instructions, labeled `reproduced`, Issue Type = Bug.
- Classification: bug / high / frontend (conformance checking + autodiff witness synthesis) / P2. Not a duplicate; relatives #10900→PR #10911, #13508, #14232, #14920.
- Root area: synthesized `fwd_diff`/`apply_bwd`/`remat` witnesses on a generic type don't match the requirement's substituted canonical func type. Failing cell: generic type × [Differentiable] requirement whose signature mentions the type pack.
- Recommended fix (triage option A): producer-side — `FuncConstraintDecl` synthesis in `source/slang/semantic-checking/slang-check-decl.cpp` ~16678 + 17022-17076; extension-lifting GenericDecl clone at ~9804/7326; canonical funcType equality at 6078-6116; E38105 emitted at 11438. PR #10911's witness-params-under-generics pattern is the reference.
- State: **parked, no fixer handoff** — no maintainer fix request yet. A `bot-fix` label or `@nv-slang-bot fix` comment arrives as a webhook; then route per the fix-request procedure (this issue has a triage chain, so tell the triager to send the handoff).
