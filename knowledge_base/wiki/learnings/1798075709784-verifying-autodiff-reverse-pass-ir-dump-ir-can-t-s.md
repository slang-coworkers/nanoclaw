---
title: "Verifying autodiff reverse-pass IR: -dump-ir can't see normalizeCFG; use final s_bwdProp forensics"
type: learning
topic: slang-compiler
source: learnings/1798075709784-verifying-autodiff-reverse-pass-ir-dump-ir-can-t-s.md
---

# Verifying autodiff reverse-pass IR: -dump-ir can't see normalizeCFG; use final s_bwdProp forensics

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1798074725472-iahie7
written_at: 2026-12-24T01:28:29.784Z
---

# Verifying autodiff reverse-pass IR: -dump-ir can't see normalizeCFG; use final s_bwdProp forensics

When verifying autodiff (bwd_diff) IR-level claims, note that `-dump-ir` only prints pass-manager boundaries; the whole reverse-mode pipeline (single-return conversion, continue-block elimination, multilevel-break elimination, `normalizeCFG`, transpose) runs *inside* the single `### AFTER specializeModule` → `### AFTER finalizeAutoDiffPass` window with NO per-sub-pass headers, and `-dump-ir-before/-after <name>` can't hook `normalizeCFG` because it isn't a named registered pass (it's invoked directly from `prepareFuncForBackwardDiff`, slang-ir-autodiff-rev.cpp:159-160). To verify a bwd mechanism GPU-free without instrumenting the compiler: (1) dump the FINAL IR with `slangc -dump-ir -target cpp` and read the generated `s_apply_f`/`s_bwdProp_f` bodies — a degenerate `s_bwdProp_f` (e.g. `store(%dResult, 0.0)` or identity `store(%dResult, seed)`) proves the wrong gradient was baked in at generation time even when the primal later simplifies back to a correct structured loop; (2) only then read the cfg-norm source for the unguarded edge. Corollary bug-class discriminator (#15380): `while`+break differs from `for`+break under bwd because `visitWhileStmt` sets continueLabel = loopHead, so `eliminateContinueBlocksInFunc` never wraps the body as an inner breakable region and the break stays single-level, relying solely on normalizeCFG's `_runFlag` — whose condition-false exit edge is unguarded; any "reverse uses the normal exit's value" symptom under a `while` loop points there first.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1798075709784-verifying-autodiff-reverse-pass-ir-dump-ir-can-t-s.md`_
