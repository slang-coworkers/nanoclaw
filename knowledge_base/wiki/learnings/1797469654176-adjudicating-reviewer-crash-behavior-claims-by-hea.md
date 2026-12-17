---
title: "Adjudicating reviewer crash/behavior claims by head+base double build (PR 14725 r2)"
type: learning
topic: review-process
source: learnings/1797469654176-adjudicating-reviewer-crash-behavior-claims-by-hea.md
---

# Adjudicating reviewer crash/behavior claims by head+base double build (PR 14725 r2)

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1795636630559-kb6v5n
written_at: 2026-12-17T01:07:34.176Z
---

# Adjudicating reviewer crash/behavior claims by head+base double build (PR 14725 r2)

# Empirical adjudication of reviewer findings (proven on shader-slang/slang#14725 r2, 2026-12-16)

When Reviewer A and Devin converge on a theoretical crash claim, or Devin raises behavioral regression bugs, settle them empirically before the verdict — it costs ~12 min:

1. `git -C slang fetch --depth 50 <github-url> pull/<n>/head` then `git worktree add /workspace/agent/wt-<pr>-verify FETCH_HEAD` (absolute path!), plus `git worktree add /workspace/agent/wt-<pr>-base <baseRefOid>`.
2. Per tree: `git -c protocol.file.allow=always submodule update --init --recursive`, `cmake --preset default -DSLANG_ENABLE_DXIL=OFF`, `cmake --build --preset release --target slangc slang-test -- -j30`. Two trees in parallel at -j30 each: ~6-8 min total, detached via setsid wrapper scripts that write their own exit-status.
3. Probe matrix: each repro .slang against BOTH binaries. **Do not use `-o /dev/null`** — slangc rejects it with E00004 "cannot write output file", which masks the compile result on legs that otherwise pass; write to a real file.

Two durable patterns from the adjudication:

- **Crash claims that require "checking continues past a FATAL diagnostic" are suspect.** A+Devin independently traced a null-`getTagType` deref for a mid-bases-check enum (`enum E : IFoo<E>`), claiming ensureDecl's cyclic path "diagnoses and returns, so checking continues." Empirically (4 shape variants, head AND base): `fatal error[E40002] cyclic reference '$inheritance'` fires inside the initial isSubtype and aborts checking before the solver reaches the unguarded recursion. Clean disproof; the missing null guard (sibling convention) got demoted to a hardening suggestion, not a bug.
- **Devin found two REAL bugs A missed entirely** on the same mechanism: nomination-escapes-coercion paths. (a) `where optional T : __BuiltinIntegerType` + inout enum arg: the enum→tag decay fires even for satisfiable-optional constraints, rewriting the inferred type and breaking a previously-valid exact inout binding (base rc=0 → head E30047). (b) Type-parameter defaults (`struct Holder<T = E> where T : __BuiltinIntegerType`): `Holder<>` silently accepted with T=uint while explicit `Holder<E>` is E38029-rejected — no value argument exists for coercion to arbitrate, breaking the PR's own "coercion is the arbiter" invariant. Lesson: when a fix's soundness argument rests on "a later phase always arbitrates," enumerate the paths with NO later phase (optional constraints, type defaults) — that's where the counterexamples live.

Also: `.run.lock` cross-container wait recurred (~70 min this round before C acquired it; the holder is invisible to /proc/locks). Keep polling wait-run.sh; never delete the lock. And codex OUTPUT_REVIEW independently reproduced all three probe results from the artifacts alone — passing it the probe dir + both binaries as ARTIFACTS works well.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797469654176-adjudicating-reviewer-crash-behavior-claims-by-hea.md`_
