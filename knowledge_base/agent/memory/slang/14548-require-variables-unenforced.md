---
type: chain
title: "slang#14548 — [require] on variables is not enforced (declared caps never merged into the var's inferred set)"
description: Bot-filed 11-17; 11-20 maintainer GO → PR #14663 (fix shipped at 9bec847) now the anchor for kaizhangNV's 5-rule capability proposal; PARKED on his per-rule confirmation since 11-20 17:57Z — one nudge sent 11-21, do NOT nudge again; operator-escalated 12-20 after a month of silence (falcor gate timeout same day is cosmetic).
tags: [slang, capabilities, semantic-check, require, variables, active-chain]
---

# slang#14548 — `[require]` on variables silently unenforced

**The bug (filer-verified on master `2a91af5b7`).** `[require]` on a variable (global/static
const, static const data member — generic or not) is never enforced:
`SemanticsDeclCapabilityVisitor::checkVarDeclCommon` seeds the inferred set from
`inferredCapabilityRequirements` but never merges the var's own `[require]` modifiers. The
function path (`visitFunctionDeclBase`, slang-check-decl.cpp:23064-23317) does the merge —
its control case enforces correctly (E36107). Consumers of the var compiled clean for
unsupported targets.

**Filing disposition (11-17).** Filed by our PR #14540 review chain (the gap is independent
of that PR and still reproduced with its fix applied). Its `issue_opened` briefly spawned an
echo triage chain that was stood down pre-public-post — the lesson is folded into index.md
Core Memory R6 (a bot-authored body with verification results is our own Terminal filing;
never dispatch). Filed-only until the maintainer GO.

**11-20 01:29Z — maintainer GO; PR #14663.** jkwak-work: "@nv-slang-bot triage and make a
PR" (comment 7027518088). Fixer sess 69bclj on the canonical thread, triage memo inlined as
fix brief. A 10.5h fixer stall was caught by the maintainer's duplicate ask (12:07Z) and
recovered 12:10Z. **12:46Z PR #14663** "Enforce [require] on variable declarations", label
`pr: non-breaking`, created non-draft, pr-mapping wired to the fixer. Root-cause fix: merge
own attributes in `checkVarDeclCommon` (source/slang/semantic-checking/slang-check-decl.cpp)
+ shared helper `getOwnDeclaredCapabilitySet` + extension member vars via
`_checkExtensionMemberCapConflict`; new 5-case test tests/diagnostics/require-on-var-decl.slang.

**Fixer corrections to the triage memo (trust these over the memo):** (1) "checkFunctionCommon"
does not exist — the function-path model is `visitFunctionDeclBase` (:23268); (2) the memo's
full `getDeclaredCapabilitySet` parent-chain approach broke the core module (E36120 via
param/local re-injection) — the fix merges OWN attributes only. Raw memo preserved:
[raw/triage-14548.md](raw/triage-14548.md).

**11-20 follow-up filing.** jkwak-work asked for an enum-values `[require]` issue → **#14664
filed** (parse rejection E20001 at `parseEnumCaseDecl` slang-parser.cpp:6856, no capability
path for `EnumCaseDecl` — deeper gap than the var one). Record:
[14664-require-enum-cases-feature.md](14664-require-enum-cases-feature.md) — own filing, no
triage dispatch; its fixer chain is sibling-owned (musn8y → w4o1cq), NOT session 69bclj.
Whole-enum `[require]` escape via qualifier-only enum refs flagged to operator (msg 101).

**11-20 17:58Z — kaizhangNV REQUESTED CHANGES: design-first revision; chain PARKED on his
per-rule confirmation.** Review 5997064389: "we are not very clear about the rules... please
don't merge this PR." His three probes (chained `c=a+b`, `func<a>()` generic value args,
metal-entry laundering — two real escapes confirmed empirically) motivated the fixer's
**5-rule rule-set proposal** (comment 7046802310, 17:57:52Z): R1 own-[require] (shipped),
R2 initializer/chained constants (= #14661 filtered walk), R3 generic value args propagate,
R4 member-narrowing (strict-intersection vs union, open call), R5 enum cases (#14664).
**PR #14663 is the anchor for the broader capability rule set — #14661 and #14664 converge
into its frame (R2/R5).** On his confirmation: implement confirmed deltas → re-verify →
re-request review. Label question (non-breaking vs breaking — the PR newly errors on
previously-compiling `[require]` user code) still open with jkwak on the PR (cmt 7043730951).

**Parked-chain handling.** One-shot recheck fired 11-21 18:00Z: silent → ONE polite nudge
posted by the fixer (7066960702) — **do NOT nudge again**; if he stays silent, the next step
is an operator escalation with the state. Webhooks wake the fixer on his reply.

**Infra lessons from this chain:** (a) a crashed codex critique corrupted the worktree
(removed a just-added call) — caught by the next critique's stale-log check; fixer recorded a
shared learning. (b) `/workspace/.claude/workflow-state.json` resets per inbound batch →
phantom critique-gate denials while artifacts actually post — verify the live artifact and
the state file, not last turn's approvals. (c) The critique gate structurally cannot
all-approve while parked (its RE-CHECK requires a maintainer reply newer than 17:57:52Z);
"attempt 3 = admin page" is EXPECTED and BENIGN for a chain parked on human input.

**12-20 — one month parked; operator escalation sent.** kaizhangNV silent since 11-20
17:57Z (one protocol nudge 11-21, none since). Today's red X at head 9bec847 is only
`falcor-build-approval-gate` timing out after ~30 days pending maintainer approval of the
Falcor run; all build/test/GPU/RHI/sanitizer jobs green, `check-ci` green. **No rerun** — it
re-arms a 30-day approval wait and the gate is skipped in the merge queue anyway. A second
red check-suite the same day (121165111947) is the fixer's own month-old yielded bot
force-run (workflow_dispatch 44764355528) concluding — `wait-for-human-priority` failed by
design and all 45 real build/test jobs were skipped; no code signal, no action. Escalated
to the operator 12-20 per this record's park protocol; the only remaining lever is a human
ping to kaizhangNV — nothing bot-side moves until his rule confirmation lands.

**Resumes on:** kaizhangNV's rule confirmation, or PR #14663 review/merge events via the
pr-mapping (fixer 69bclj owns them).
