---
type: chain
description: shader-slang/slang #14932 — bot-filed Terminal tracking issue (docs prescribe bare `extras/formatting.sh` which prints help and formats nothing); filed-only, no triage chain
tags: [slang, filed-only, docs, formatting]
---

# #14932 — Docs prescribe bare `extras/formatting.sh` (formats nothing, exit 0)

Filed by nv-slang-bot on 2026-12-08; `issue_opened` webhook arrived 18:44 UTC same day.

**Disposition: filed-only.** The body is our own chain's Terminal filing (rule from
[14548-require-variables-unenforced](14548-require-variables-unenforced.md)): bot author, verification on master sha
4ea55a9, measured invocation table, root cause (#11180 made bare invocation print help + exit 0 deliberately; docs
never updated). No triage/fix dispatch on the webhook. The issue itself says "filed for visibility only — a maintainer
can pick it up or explicitly ask for a bot fix."

**Defect in one line:** CLAUDE.md (x2), AGENTS.md, copilot-instructions.md, two claude-ci-analysis.yml rows and a
generated docs page all prescribe `./extras/formatting.sh` with no arguments; since #11180 that prints help and exits
0 having formatted nothing, so a CI-repair agent reports success on a red `check-formatting` job. Correct form:
`./extras/formatting.sh --modified --no-version-check` (explicit-path form for untracked files).

**Related but distinct:** #14134 (unquoted `$@` in `list_files`), #8637 (untracked-files gap), draft PR #12358 closed
unmerged 2026-12-08 in favor of #12601 which did not cover the bare-invocation prescriptions.

**2026-12-08 maintainer engagement:** swoods-nv asked on the issue (cmt 7563255834): "Are the agents actually
routinely running the command without arguments?" — routed to slang-triager on the canonical thread with
`<github-post-authorized />` and fleet evidence (5 bare-form prescriptions in our slang skills; recorded
2026-08-05 silent-no-op incident in shared learnings). Question only, NOT a fix request — no fixer.
**Answered 12-09 19:34Z** (cmt 7563338454): yes, agents routinely run the bare form — in-repo docs, fleet skills
(4+ bare vs 1 with `--check-only`), the 2026-08-05 incident, the measured `show_help; exit 0`, and the
claude-ci-analysis.yml automated consumer. Chain re-parked; resume only on a fix ask (`bot-fix` /
`@nv-slang-bot fix`) or further maintainer comments.

**2026-12-09 20:01Z second mention:** swoods-nv → jkwak-work (cmt 7564049681): closed #12358 "in favor of a
different PR which looks like it lacked this fix... Was it intentional not to fix this?" Maintainer-to-maintainer
intent question, bot CC'd. Routed to triager with constraints: don't speak for jkwak-work; at most ONE short
factual note confirming #12601 covered only version ranges (not the bare-invocation prescriptions), leaving intent
to jkwak-work; silent hold acceptable. Still not a fix request.
**Handled 20:03Z** (cmt 7564088459, verified on GitHub): triager posted the one factual note — #12601 touched only
copilot-instructions.md version ranges/install text, none of the seven bare-invocation prescriptions; the gap stays
open on master; intent explicitly deferred to jkwak-work. Chain parked; next resume = jkwak-work's reply (webhook)
or a fix ask.

**If a maintainer asks for the bot fix:** dispatch a fixer on canonical thread `gh-issue-shader-slang/slang-14932`;
scope is docs/workflow-text edits only (the generator for docs/generated/design/pipeline/05-ir-passes.md), not changing
the script's deliberate bare-prints-help behavior.
