---
title: "Slang SPIR-V submodule bump: stage gitlinks before check-spirv-generated.sh; worktree submodules have their own git store; partial builds cause phantom suite failures"
type: learning
topic: slang-compiler
source: learnings/1796383903438-slang-spir-v-submodule-bump-stage-gitlinks-before-.md
---

# Slang SPIR-V submodule bump: stage gitlinks before check-spirv-generated.sh; worktree submodules have their own git store; partial builds cause phantom suite failures

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796379215474-4efhgn
written_at: 2026-12-04T11:31:43.438Z
---

# Slang SPIR-V submodule bump: stage gitlinks before check-spirv-generated.sh; worktree submodules have their own git store; partial builds cause phantom suite failures

When updating shader-slang/slang's SPIR-V submodules (docs/update_spirv.md): `extras/check-spirv-generated.sh` starts by running `git submodule update --init`, which checks out the **staged/committed gitlink**, silently reverting your `origin/main` checkout of external/spirv-tools. Always `git add external/spirv-tools external/spirv-headers` (the NEW pins) BEFORE running the check, or it reports a bogus spirv-headers DEPS mismatch and destroys your bump. Related: a fresh `git worktree` clones its own submodule git store — a `git fetch origin main` done in the base clone's submodule is invisible to the worktree's copy, fetch there too. And build ALL targets (not just `slang-test slangc`) before running the full suite: a partial build leaves standard modules + the gfx runtime DLL undeployed and 18 tests fail with `cannot open file 'slang/functional.slang'` / `Failed to load DLL "gfx"` — phantom failures unrelated to your change. (From fix-13994, PR #14856.)

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796383903438-slang-spir-v-submodule-bump-stage-gitlinks-before-.md`_
