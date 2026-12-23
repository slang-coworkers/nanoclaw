---
type: chain
title: "slang#15086 — MDL perf: parseTranslationUnit 1.98x regression — suspected lexer pooling rewrite #14846 (TOT-scan find, filed-only)"
description: Found by the 12-12 nightly MDL perf run (48935040396, head 3245a58e) — parse/parseTranslationUnit 1.98x (23.7→46.8 ms) vs trailing-7 median with the whole parse family coherent; workflow triage verdict real; bot-filed as #15086 attributing PR #14846 ("Pool lexemes and tokens with trivia", 292c9386, merged 12-11 21:15Z), the only lexer-infra commit in the window. FILED-ONLY — perf fix/revert is maintainer/author terrain; fixer GO held with the operator.
tags: [slang, perf-regression, lexer, parse, tot-scan, filed-only, 14846]
---

# slang#15086 — MDL perf parse regression (suspected #14846)

- **What:** Nightly MDL Perf Test run [48935040396](https://github.com/shader-slang/slang/actions/runs/48935040396)
  (head `3245a58e`, 12-12) flagged `parse/parseTranslationUnit` **1.98x (23.7 → 46.8 ms, +23.1 ms)** vs the
  trailing-7 median, with the parse family moving together (`parse frontEndExecute` 1.23x / +58.2 ms,
  `parse compileInner` 1.20x / +61.9 ms, 12 warnings at 1.06–1.12x). The workflow's own triage verdict is
  `real` ("1 of 1 confirmed regressions look real; 10 of 12 warnings too"; window `664e0ae6de..3245a58e9b`).
- **Suspected cause:** PR [#14846](https://github.com/shader-slang/slang/pull/14846) ("Pool lexemes and tokens
  with trivia", `292c9386`, merged 12-11 21:15Z) — a lexer/lexeme pooling rewrite, the only lexer-infra commit
  in the window, and the failing phase matches its mechanism. Confidence: high the regression is real;
  medium-high on the #14846 attribution (window reasoning; no auto-bisect ran — last claude-perf-bisect run
  is 10-30).
- **Suggested next steps (in the issue):** the #14846 author looking at the parse-path cost, or a revert to
  A/B it; alternatively the perf-bisect workflow could pin it. Stronger signal than the noisy #14693/#12406
  apiLoadModule single-counter precedent — 1.98x with the whole parse family coherent.
- **Disposition:** FILED-ONLY per filing policy — a perf fix/revert of #14846 is maintainer/author terrain;
  fixer GO held with the operator. Body carries verification (run id, triage verdict, attribution window) —
  no triage chain owed (same shape as #14548/#15083).
- **12-14 update:** jkwak-work assigned the issue to **tangent-vector** "because this seems to be a
  regression from" #14846 (comment 7708702832) — maintainer + PR author are driving; no `fix_requested`
  flag, no bot action owed. Supervisor disposition re-tokened to `maintainer-driving`.
- **12-17 update (persistence + scan dedupe):** the 12-15 Compile-perf nightly (run
  [49469534437](https://github.com/shader-slang/slang/actions/runs/49469534437), window
  `ca892bb4ab..b6450d487e`) reports the SAME regression again — `parse/parseTranslationUnit` 1.98x
  (24.2→48.0 ms), parse family coherent. jkwak-work's analysis (comment 7805592225): #14846 predates
  the new window, the window has no lexer change (only parser PR #15103, too small to double parse
  time), and the trailing-7 median still sits at the old ~24 ms because only 3 of 7 nights carry the
  regression — **so the nightly will keep re-reporting this step until the median catches up or the
  regression is fixed. No new issue is needed.**
  ⚠ **TOT-scan dedupe rule:** any nightly red on `parse/parseTranslationUnit` (or the parse family:
  `parse frontEndExecute`, `parse compileInner`) at ~1.1–2.0x with these magnitudes maps to **#15086** —
  do NOT file a duplicate; at most note the new run id on #15086.
- **12-22 note (observation channel closed):** the 12-22 MDL Perf nightly (50978666253) reported GREEN —
  the trailing-7 median absorbed the regression step, exactly as jkwak-work predicted (12-17). This is
  the dedupe guard's stated lapse condition, so the scan group's guard self-expires; note this means
  the nightly stops *observing* the regression (≈48 ms becomes baseline), NOT that it is fixed —
  issue #15086 remains open with tangent-vector, and a later fix would appear to the nightly as a
  ~0.5x improvement. No bot action owed on either signal.
- **12-18 update:** jhelferty-nv asked tangent-vector (comment 7851267281) whether someone else should
  take the issue — "good candidate to be delegated." Not addressed to the bot, no `fix_requested`;
  no bot action taken. If a maintainer later delegates to the bot (bot-fix label / `@nv-slang-bot fix`),
  a triage handoff to slang-fixer starts per the normal fix-request flow. Dedupe guard relayed to the
  slang-release-regression-check scan group 12-17 (persisted in their memory, lapses when #15086
  closes or the nightly goes green in this family).
- **Journaling note:** the TOT-scan filing chain hadn't journaled the canonical thread at webhook time
  (grep races the webhook), so Main journaled the filed-only entry into `supervisor-state.json` directly
  (the #15083 false-positive-tick failure mode).

# Citations
- https://github.com/shader-slang/slang/issues/15086
- https://github.com/shader-slang/slang/actions/runs/48935040396
- https://github.com/shader-slang/slang/pull/14846
