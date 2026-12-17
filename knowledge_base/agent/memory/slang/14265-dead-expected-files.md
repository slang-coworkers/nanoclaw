---
type: chain
title: slang#14265 — tests: remove unused `*.expected` files for filecheck=, diag= and disabled tests
description: Maintainer (jkwak-work) self-filed and self-assigned test-hygiene issue, 2026-11-03 22:00Z. Asks nothing of the bot -> held: NO dispatch, NO bot post. Resume only on an @nv-slang-bot mention or an operator ask.
tags: [test-infra, slang-test, expected-files, maintainer-owned, held]
---

# slang#14265 — dead `*.expected` files

**11-03 22:00Z, `issue_opened`.** Live read (11-03): OPEN, author **jkwak-work**, assigned to jkwak-work by
jkwak-work at filing (timeline `assigned`, 22:00:48Z), 0 labels, 0 comments, no linked PR.

**Ask.** `slang-test` reads a `.expected` file only for a test line with neither `filecheck=` nor `diag=`
(`_validateOutput`, `tools/slang-test/slang-test-main.cpp`). Of 184 tracked `.expected` files: 83 still read,
5 `filecheck=`, 67 `diag=`, 5 `DISABLE_TEST`, 24 with no matching test (script-found; check by hand). Work:
delete the 77 dead ones (keep a disabled line's file if it will be re-enabled), hand-check the 24, keep the 83.
Follow-up idea: `slang-test` warns/fails on a `.expected` that its line never reads.

**Disposition: held, nothing dispatched or posted.** Third same-day issue in the class of
[#14215](14215-validate-with-downstream-compiler.md) (the context it names) and
[#14258](14258-check-not-old-error-format.md): a maintainer filed and self-assigned the work and asked the
bot for nothing. The stand-down comes from the self-assignment, not from an R6 hold.

**Resume** only on a comment that @-mentions @nv-slang-bot, or an operator ask. Mentions arrive as webhooks,
so no re-check timer.

**11-05 ~19:3xZ — PR #14355 by jkwak-work** ("Part of #14265", head 5a9760a6): deletes 48 dead `.expected`
files, makes `slang-test` fail on an unused `.expected` and on `filecheck=`+`diag=` on one line, splits 5
preprocessor tests (one `DISABLE_TEST` for #14354). Maintainer-authored, so still no bot dispatch. Its
`pr_ready_for_review` was NOT forwarded (slang-pr-approver paused); queued in `data/archive/approver-pause-queue.md`.

**2026-12-16 (approver retirement):** the PR-approver groups are retired for good; the approver-pause queue moved to `data/archive/approver-pause-queue.md` and nothing is re-dispatched from it. Ready human-PR review routing follows the `slang-github-webhook` skill's "Reviewable PR events" section. Entries above that say "queued for unpause" record what happened then, not an owed next step.
