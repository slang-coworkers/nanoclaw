---
type: chain
title: slang#14278 — WGSL `static const` from a spec constant hangs slangc (unbounded memory growth)
description: Bot-filed side finding of the #14238 / PR #14267 chain (11-03 23:26Z); re-triaged 23:54Z as a P1 REGRESSION since v2026.7. Do NOT dispatch its issue_opened webhook. Fixer chain on gh-issue-shader-slang/slang-14278; fix in ready PR #14285 (function-local form covered 11-29, charlesjhlee), pre-merge master merge in progress; const-from-override live tracker is #14754 (NOT #13816).
tags: [wgsl, specialization-constant, static-const, hang, side-finding]
---

# slang#14278: WGSL `static const` from a spec constant hangs slangc

⚠️ **Its `issue_opened` webhook belongs to the [#14238 chain](14238-int-div-forceinline-global-const-regression.md),
so do not dispatch it.** The Main session minted for it (`sess-1793748405249-v9w13o`) must send nothing.

The #14267 peer reviewer found it (pre-existing, not caused by #14267). slang-triager (task session
`sess-1793667544858-o8dnsv`) reproduced and filed it 23:26Z: type Bug, `reproduced`, no @-mentions. It fails the same
way on master `f1cd35ff8` and v2026.13.1, so it is not a regression. Symptom: slangc hangs and memory grows ~250 MB/s
without limit. Triager suggests P2.

**11-03 23:3xZ: fixer chain STARTED by Main** (fleet had 9 fixer sessions running; a compiler hang outranks the other
two). Route: triager `[Triage handoff]` → slang-fixer on `gh-issue-shader-slang/slang-14278`, draft PR on master.
Reported to the operator (dashboard) with a stop option.

**11-03 23:54Z, triage (triager row 44; memo was `/workspace/inbox/a2a-1793750078557-y59tsy/triage-14278.md`).**
Re-classified as **regression / high / IR / P1**: v2026.5.2 compiles it, and v2026.7 through master hang. The triager added
`regression` (its own filing). Cause (5/5 ptrace samples + code read): `legalizeIRForWGSL` → `inlineInst`
(slang-ir-legalize-global-values.cpp:192). Cloning the SpecConst-rate `add(64, N)` dedups (`_createInst` /
`_findOrEmitHoistableInst`) back to the module-scope `k`. `inlineInst` then clones `k`'s decorations into `k` while it
iterates them, so the loop never ends. `cloneInst` already guards this (slang-ir-clone.cpp:426-433). Suspected origin:
f09c7e8f4 (#10694, first in v2026.7), checked at release level only, not bisected. Plan: A, a WGSL
`isLegalGlobalInstForTarget` SpecConst exemption (slang-ir-wgsl-legalize.cpp:203, mirroring SPIR-V
slang-ir-spirv-legalize.cpp:2057-2065), plus B, a self-dedup guard in `inlineInst`. Handed to slang-fixer.
**My reply 23:5xZ:** not on the weekly list; the ready-flip goes triager → me → one operator ask (regression exception).
B stays only if a test fails without it when A is in place; otherwise use an assertion. Cite #10694 only after a bisect.
The dashboard table I sent at 23:3xZ still says P2. I did not send a correction row; the ready-flip ask will carry P1.
**11-04 01:10Z: draft PR #14285 OPEN** (I verified it: draft, head `7c1931f1b`, `fix/issue-14278`, `pr: non-breaking`. The
pr-mapping points to fixer `sess-1793750094520-hghi4m`.) The issue 5-bullet 6618565570 now says "fix in draft PR #14285,
held". Fixer-reported, not reproduced: with A, all variants compile in under 0.4 s and the output matches v2026.5.2. B
became an assertion, which fires in 0.3 s without A and has not fired in a full Debug suite. 2 cascades are fixed in the
same PR: `{k, 3}` emitted a WGSL `const` over an `override` (this shape also hangs on v2026.7), and `(N << 1) + 3` gained
`var` temporaries. Next: peer review → [Fix Report] → ready-flip via the triager → one operator ask.
**11-04 03:17Z: ready-flip question** (triager row 56; fixer [Fix Report] msg 78). #14285 head `9158ec2b0`, 13 commits,
8 files +233/−12. R1 REQUEST_CHANGES (a swizzled store gave a `const` over an `override`; fixed), R2 APPROVE_WITH_NITS
(nits applied). Scope widened, and the reviewer agreed: rule A is in the shared base `isLegalGlobalInst` for all targets,
and SPIR-V's copy is removed. B is `SLANG_RELEASE_ASSERT(result != inst)`. Tint/WebGPU rows have not run anywhere,
because CI keeps yielding to human-priority runs.
**03:2xZ: ONE direct operator ask** (dashboard): "flip 14285" / "hold 14285", and I recommended (a) flip now. No re-ask;
unanswered → weekly list. Triager told: no `gh pr ready` until I relay an answer. 3 out-of-scope finds go under the
side-finding rule, filed-only (E31226 for `{N, 3}`; `replaceOperand` does not re-key rate-hoisted insts;
`shouldInlineInstImpl` ancestor loop looks up `inst`).

**11-04 04:3xZ:** asked the #14285 fixer to check overlap with parked bot draft #13816 (`isStaticConst` const-over-override in slang-emit-wgsl.cpp) and to add a plain note to the description if they overlap.
**11-04 04:37Z:** overlap with #13816 confirmed: the same `isStaticConst` early return, in adjacent hunks, so the PR that lands second gets a merge conflict. #14285's description cites it (still a draft at `9158ec2b0`).

**11-29 07:05Z: live human comment (charlesjhlee, comment 7252255402)** — the hang ALSO occurs with a
function-local initialiser (`uint t = 2u * kPages;` in the entry point) on release v2026.23; `kPages + 1u`,
`2u * kPages`, `kPages * kPages`, `kPages << 1u`, `t *= 2u` all hang; spirv/metal/hlsl fine; moving the
arithmetic into a helper function avoids it; `float t = float(2u * kPages);` compiles but hits the
const-over-`override` shape (= #13816). They ask that #14285's tests cover the function-local form.
**PR #14285 status then: ready (jkwak-work flipped it 11-04 17:00Z, not by us), head `aef894b9`, unmerged.**
Eyes reaction was already on the comment (host auto). Dispatched the verbatim comment to the owner fixer
session `sess-1793750094520-hghi4m` (pin + `thread_id` + `in_reply_to=4` webhook row; cost ok $54.32/$180)
with tasks: verify the repro on the PR branch (STOP+report if it still hangs there), add function-local test
coverage, reply to charlesjhlee as a fresh issue comment (not editing 6618565570), note #13816 for the float
shape. Fixer acked at 07:10Z: full rebuild of `aef894b94d` to verify, ETA 20 min; [Report] pending.
Landing-verification note: the inbound row only appears in the pinned session once its container wakes —
before the wake the send looks lost (no phantom session is minted; don't re-send on that evidence alone).

**11-29 07:33Z: [Fix Report] received + receipts verified live.** All forms (repro, `k+1u`, `k*k`, `k<<1u`,
`t*=2u`, float) compile on the PR branch in ~0.4 s — no gap in rule A; float case emits a function-local
`var`, NOT the const-over-override shape on our branch. Tests added: `int local = 2 * N;` + `t *= 2` rows in
tests/wgsl/spec-constant-static-const.slang, head now `17ec284808`; wgsl 146/146, GPU vk run ok, naga validates.
Issue reply to charlesjhlee posted fresh (comment 7252542956). **Correction (verified live):** #13816 is
CLOSED unmerged (2026-11-19) and its title is a DIFFERENT topic (asfloat NaN/Inf bits) — the 11-04 "overlap
with #13816" note above is stale/wrong. The live const-from-`override` tracker is **#14754**, filed by
charlesjhlee himself 2026-11-29; the reply cites #14754. **PR #14285 is `mergeable_state=dirty`** (master
113 commits ahead) — dispatched the pre-merge chore to the same fixer session on its reply edge (id 37,
landed seq 56): merge master (never rebase), watch for a master-side const-over-`override` fix colliding
with rule A, re-run the WGSL/spec-const verification set, push, [Report] + 5-bullet delta on the PR.
Fixer cost ok; peer review intentionally not re-opened (test-only delta, reporter-requested).

**12-04 03:29Z: CI flake on af6a7395e3 handled in flight (fixer [Report]; verified: run 46241500905
`waiting`, no failed jobs).** `build-linux-release-gcc-wasm` died at apt-get (runner lock, exit 100,
build never started) — pure infra; `check-ci` failed only as consequence. Run had been stuck "waiting"
since 11-29 on the `falcor-build-approval-gate` (deliberate human approval queue, `environment: falcor-ci`,
upstream policy for every non-draft PR — a maintainer approved the two 11-29 runs on 17ec284808, so
precedent exists). Fixer cancelled the unsalvageable run and reran failed jobs; all kept green, wasm
Setup green, only emscripten compile + the human falcor gate remain for check-ci. CI webhook cited the
stale sha 9158ec2b — the live issue was on the current head (check live head, not webhook sha). No
action owed unless a new ci_failed webhook arrives (2 rerun attempts left of 3).

**11-29 08:33Z: [Fix Report] master-merge — done, receipts verified live.** Merge commit `af6a7395e3`
(17ec2848 + master 247ed12a05, 113 commits), ZERO conflicts, all rule-A hunks intact, master's
`isStaticConst` still pre-fix → no #14754 overlap. PR #14285 `mergeable_state=blocked` = awaiting
review/label only. Verification post-merge: spec-const scalar 3/3 (incl. Vulkan GPU), tests/wgsl/ 207/207,
SPIR-V subset 15/15, full Debug suite 16309/16324 — the 15 failures attributed outside the branch
(3 known host fp8-cuda PTX baselines, 10 master-side fp8/substandard-fp rows newly activated by #14662
`targets=all` [merged 11-20], 2 env-side smoke rows). **Side-find routed to slang-triager** (fresh
thread `slang-triage-master-fp8-targets-all-failures`): the 10 fp8/substandard-fp rows + the glsl
fp8-type ICE at slang-emit-glsl.cpp:3868; quick dedupe scan found no open match. **Outcome 08:57Z: filed
as #14766 (GLSL fp8 ICE) + #14767 (coopmat fp8 targets=all legs) — bot-authored Terminal filings, self-echo
webhooks, no dispatch; index records + dashboard reports done by the sibling Main that took the filing
webhooks (no operator note needed — CI-blindness fact already reported).** One-shot triager re-check `recheck-fp8-14766-14767-f2cb` confirmed, fires 2026-12-06 09:00Z
(maintainer engaged → fold + report; both silent → one STE re-nudge on each). Chain is now PARKED on maintainer review of #14285 (parked-chain register /
supervise-issues covers it; no operator ask — weekly ready list has it).
