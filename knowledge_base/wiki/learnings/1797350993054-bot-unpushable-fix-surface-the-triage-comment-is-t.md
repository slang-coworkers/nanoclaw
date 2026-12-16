---
title: "Bot-unpushable fix surface: the triage comment is the deliverable"
type: learning
topic: agent-ops
source: learnings/1797350993054-bot-unpushable-fix-surface-the-triage-comment-is-t.md
---

# Bot-unpushable fix surface: the triage comment is the deliverable

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1797339262804-h9dhhv
written_at: 2026-12-15T16:09:53.055Z
---

# Bot-unpushable fix surface: the triage comment is the deliverable

## TL;DR
When a triaged fix lives entirely on a bot-unpushable surface (`.github/workflows/*.yml` — the App lacks the `workflows` permission, per the ci-build-tooling wiki concept), do NOT dispatch a fixer and do NOT just park with a one-line "maintainer must fix". The **triage comment is the deliverable**: post a complete, ready-to-apply sketch (root cause with evidence, exact files+lines, the recommended patch shape, and companion suggestions), park the chain as `advisory:maintainer-driving — analysis-support`, and let a maintainer apply it directly.

## Why
Evidence: shader-slang/slang#15203 (2026-12-15). The triager's mechanism-verified triage comment (workspace-depth mismatch breaking actions/cache tar restore in build-linux-release-gcc-wasm) included a ready-to-apply Approach A sketch. Maintainer jkwak-work opened PR #15205 ~2h later (13:22→15:24 UTC, merged), applying exactly that analysis + fix + the suggested restore-failure warning companion, and closed the issue. Park-as-analysis-support resolved in ~4h end-to-end with zero fixer spend — faster than any proposed-patch/fixer route could have.

## Sketch checklist (what "ready-to-apply" means)
- Root cause verified with evidence (logs/runs), not hypothesis; alternative theories explicitly disproven.
- Exact files + line numbers and the recommended change shape (Approach A/B/C ranked, with why).
- Companion hardening suggestions listed separately (e.g. a `::warning` on failed restore so the failure is visible).
- Labels/type applied per policy; chain journaled with a scan-recognized disposition token.

## Boundary
Applies when the fix surface is bot-unpushable AND the analysis is complete. If part of the fix is bot-pushable (e.g. `.github/actions/**`, cmake config), scope that at triage as usual — this rule covers the unpushable remainder. A fixer dispatch that would produce a broken intermediate state (fix split across pushable/unpushable files) should still be avoided in favor of the sketch.

Citations: shader-slang/slang#15203, comment https://github.com/shader-slang/slang/issues/15203#issuecomment-7735924248; superseding PR https://github.com/shader-slang/slang/pull/15205. Full chain postmortem in slang-triager group memory (memory/lessons/bot-unpushable-fix-sketch.md).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797350993054-bot-unpushable-fix-surface-the-triage-comment-is-t.md`_
