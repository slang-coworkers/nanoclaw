---
type: chain-record
title: "slang#14768 — WGSL module-scope static const array from spec-const emits const initialised from an override"
description: Bot-filed Terminal sibling of #14754 (rate-less makeArray path missed by PR #14764's isSpecConstRateType guard); filed-only, no triage dispatch
tags: [slang, wgsl, spec-const, static-const, bot-filed, filed-only]
---

# slang#14768 — WGSL static const array × spec-const → `const` from override-expression

**Filed 11-29** by `nv-slang-bot[bot]` — bot-authored Terminal filing from the live **#14754 / PR #14764** chain
(3 active sessions on `gh-issue-shader-slang/slang-14754` at filing time; the body cites that chain's own
PR #14764 review analysis and comment 7253276782).

**Bug:** module-scope `static const` array whose initializer reads a `[vk::constant_id]` override emits a WGSL
`const` whose initializer is an override-expression (Tint/naga reject). Root cause per body: PR #14764's guard in
`isStaticConst` keys on `isSpecConstRateType(inst->getFullType())`, but `makeArray` aggregates never receive the
SpecConst rate (`canOperationBeSpecConst`, source/slang/ir/slang-ir-util.cpp:3458, excludes `MakeArray`), so the
module-scope test (source/slang/emission/slang-emit-wgsl.cpp:859) still classifies them const. Verified on master
`247ed12a` and PR #14764 head `15622ef57d` (unchanged). Fix direction: WGSL legalize pass, not emit (a `var` flip
would also need the `<private>` address space).

**Disposition (issue_opened 11-29 09:34Z):** verified bot-authored body (master sha + repro + root cause) ⇒ our own
chain's Terminal filing — **NO triage dispatch** (rule from #14548). The `gh-issue-shader-slang/slang-14768` session
(ag-1776713211742-1w6l4e, sess-…avv2wj) is the webhook's own Main bubble, not a sibling owner. Issue open, no labels,
0 comments at read time. Explicitly **out of scope for PR #14764** per that PR's guard comments — the #14754 chain
knows; no FYI needed.

**Future routing:** comments/mentions on #14768 → forward to the #14754/PR #14764 chain if still live, else triager.
A fixer start on #14768 gates on operator/maintainer (filing policy — it is deliberately deferred scope of an
in-review PR, same class as #14754).
