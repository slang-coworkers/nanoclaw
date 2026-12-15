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
- **Journaling note:** the TOT-scan filing chain hadn't journaled the canonical thread at webhook time
  (grep races the webhook), so Main journaled the filed-only entry into `supervisor-state.json` directly
  (the #15083 false-positive-tick failure mode).

# Citations
- https://github.com/shader-slang/slang/issues/15086
- https://github.com/shader-slang/slang/actions/runs/48935040396
- https://github.com/shader-slang/slang/pull/14846
