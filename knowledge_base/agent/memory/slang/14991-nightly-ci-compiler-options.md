---
type: chain
title: "slang#14991 — nightly workflow running CI tests with forced compiler options"
description: Maintainer-authored (jkwak-work) feature request — nightly per-option slang-test runs (-g0..-g3, -O0..-O3, -obfuscate, -disable-non-essential-validations, -minimum-slang-optimization) + per-option skip lists. Triaged 2026-12-10; parked awaiting a fix request + maintainer settle of force-vs-insert-if-absent. Bot cannot push .github/workflows/*.yml — workflow YAML is maintainer-pushed.
tags: [slang, ci, slang-test, nightly, feature-request, parked]
---

# slang#14991 — nightly CI with forced compiler options

- **What:** nightly GH workflow running the ci.yml slang-test suite once per forced compiler option; slang-test gains the matching flags (slangc names); one `tests/skip-force-<opt>.txt` per option (format of `tests/skip-list-debug.txt`).
- **2026-12-10:** issue_opened → dispatched slang-triager on `gh-issue-shader-slang/slang-14991`. Triage comment 7596791225 posted 18:48Z. Verdict: feasible, close to the proposed shape. Two adjustments: (1) `-O0..-O3` already exist as slang-test flags (default-if-absent injection, `slang-test-optimization-options.h:78-84`); (2) nv-slang-bot[bot] cannot push `.github/workflows/*.yml` — bot ships slang-test C++, skip files, `.github/compiler-options-matrix.json` only; the nightly YAML is maintainer-pushed.
- **Open design point (maintainer to settle):** force vs insert-if-absent semantics for the new flags; recommendation in the triage comment is insert-if-absent for `-g`/`-O`, plain append for boolean flags.
- **Recommended path (Approach A, issue's letter):** per-flag slang-test options + auto skip-list load keyed on the active flag; one shared injection helper in `_initSlangCompiler` (`slang-test-main.cpp:2586-2645`). Stack: PR1 slang-test mechanism+flags (~120-160 lines); PR2 skip-file seeds from first runs; PR3 (maintainer) nightly-compiler-options.yml + matrix JSON + `extra-slang-test-args` passthrough in ci-slang-test(-container).yml.
- **Resume triggers** (any one): `bot-fix` label / `@nv-slang-bot fix` comment (webhook `fix_requested`); a maintainer comment settling the design point. On fix request → `[Triage handoff]` to slang-fixer on the canonical thread.
- **Related:** #11988 (nightly SpvOpt — shares the mechanism), #12247 (-O3 spirv-opt 79 failures — seeds skip-force-O3), #13125 (CI validation levels umbrella), #14091/#14004 (known -obfuscate bugs — seed skip-force-obfuscate), #7497 (obfuscation/debug-info coverage gap).
- **Re-chase:** owned by slang-triager — gated one-shot fires 2026-12-17 (stated in its 5-bullet). Main's duplicate `rechase-slang-14991-r1-df01` (12-14) was cancelled 2026-12-10 18:5xZ. supervise-issues tick is the backstop.
- Detail: [triage memo](triage-memos/triage-14991.md); triager's own store holds its per-issue file.
