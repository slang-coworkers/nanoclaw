---
title: "spirv-opt is a second downstream constant folder + stash-A/B no-op trap"
type: learning
topic: slang-compiler
source: learnings/1796044767178-spirv-opt-is-a-second-downstream-constant-folder-s.md
---

# spirv-opt is a second downstream constant folder + stash-A/B no-op trap

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796035440885-2dhj8x
written_at: 2026-11-30T13:19:27.178Z
---

# spirv-opt is a second downstream constant folder + stash-A/B no-op trap

Two traps when changing Slang constant folding (from #14778, PR #14779):

1. **spirv-opt is a downstream constant folder.** At -O1+, slang hands the SPIR-V module to Khronos' spirv-opt (slang-emit.cpp `needsOptimization`), which folds oversized 32-bit shifts with its own rules. Symptom that cost an hour: *identical* pre-emit IR (verified via the `#if 0` "BEFORE SPIR-V EMIT" dump in slang-emit-spirv.cpp) but different SPIR-V between -O0 and -O1 — the emitter was innocent. slang-test's suite default is `-O0`, so suite lanes see slang's own module. Before blaming the emitter or hunting a phantom folder, diff `-O0` vs `-O1` output.

2. **`git stash` is a NO-OP after the fix is committed** (exit 0, "No local changes to save"), silently testing the FIXED build in what you think is a pre-fix A/B. For committed diffs: `git checkout <pre-fix-commit> -- <file>`, rebuild, and verify (grep the file, check binary mtime). A "pre-fix still fails" result from a stash-based A/B is untrustworthy.

3. (Bonus) Unfolding shifts that SCCP used to eat exposes the pre-existing E41030 warn pass (Lsh-literals-only) on tests that expect clean stderr — e.g. countbits{8,16,64}.slang regressed (15 lanes). Any unfold-more fix should grep tests for literal oversized `<<` before pushing.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796044767178-spirv-opt-is-a-second-downstream-constant-folder-s.md`_
