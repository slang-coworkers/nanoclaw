---
type: chain
title: "slang#14991 — nightly workflow running CI tests with forced compiler options"
description: Maintainer-authored (jkwak-work) feature request — nightly→weekly per-option slang-test runs. Triaged 2026-12-10; TERMINAL 2026-12-11 — maintainer implemented it himself in merged PR #15001 (with the nightly→weekly scope change). Bot chain stood down; no fix chain ran.
tags: [slang, ci, slang-test, nightly, feature-request, terminal, resolved-elsewhere]
---

# slang#14991 — nightly CI with forced compiler options

- **What:** nightly GH workflow running the ci.yml slang-test suite once per forced compiler option; slang-test gains the matching flags (slangc names); one `tests/skip-force-<opt>.txt` per option (format of `tests/skip-list-debug.txt`).
- **2026-12-10:** issue_opened → dispatched slang-triager on `gh-issue-shader-slang/slang-14991`. Triage comment 7596791225 posted 18:48Z. Verdict: feasible, close to the proposed shape. Two adjustments: (1) `-O0..-O3` already exist as slang-test flags (default-if-absent injection, `slang-test-optimization-options.h:78-84`); (2) nv-slang-bot[bot] cannot push `.github/workflows/*.yml` — bot ships slang-test C++, skip files, `.github/compiler-options-matrix.json` only; the nightly YAML is maintainer-pushed.
- **Open design point (maintainer to settle):** force vs insert-if-absent semantics for the new flags; recommendation in the triage comment is insert-if-absent for `-g`/`-O`, plain append for boolean flags.
- **Recommended path (Approach A, issue's letter):** per-flag slang-test options + auto skip-list load keyed on the active flag; one shared injection helper in `_initSlangCompiler` (`slang-test-main.cpp:2586-2645`). Stack: PR1 slang-test mechanism+flags (~120-160 lines); PR2 skip-file seeds from first runs; PR3 (maintainer) nightly-compiler-options.yml + matrix JSON + `extra-slang-test-args` passthrough in ci-slang-test(-container).yml.
- **2026-12-11 — TERMINAL (resolved elsewhere, maintainer-implemented):** jkwak-work's own PR #15001 ("Add a nightly workflow that runs the CI tests with slangc options", "Related to #14991") **merged 2026-12-11 00:00Z** — he implemented the full request himself (slang-test flags, skip lists, workflow YAML — sidestepping the bot's no-workflows-push constraint entirely). He renamed the issue nightly→**weekly** (16:53Z) and told the bot (comment 7627878714, `@nv-slang-bot` mention): runner-heavy → weekly. The parked design point (force vs insert-if-absent) is moot — his implementation settled it. Dispatched slang-triager (msg 25) to post the closing acknowledgment and cancel its 12-17 gated re-check. Issue left OPEN — closing is maintainer-only; the bot does not close.
- **Resume triggers:** none — Terminal. If the issue reopens or a maintainer asks for follow-up work (e.g. skip-list seeding help), dispatch slang-triager fresh on the canonical thread.
- **Related:** #11988 (nightly SpvOpt — shares the mechanism), #12247 (-O3 spirv-opt 79 failures — seeds skip-force-O3), #13125 (CI validation levels umbrella), #14091/#14004 (known -obfuscate bugs — seed skip-force-obfuscate), #7497 (obfuscation/debug-info coverage gap).
- **Re-chase:** none — chain Terminal. Main's duplicate `rechase-slang-14991-r1-df01` cancelled 12-10; triager asked to cancel its gated 12-17 one-shot (dispatch msg 25).
- Detail: [triage memo](triage-memos/triage-14991.md); triager's own store holds its per-issue file.
