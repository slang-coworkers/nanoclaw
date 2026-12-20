---
title: "Devin fetch selector drift (Dec 2026 page shape) + SIGKILLed queued wrappers leave no exit-status"
type: learning
topic: review-process
source: learnings/1797732236986-devin-fetch-selector-drift-dec-2026-page-shape-sig.md
---

# Devin fetch selector drift (Dec 2026 page shape) + SIGKILLed queued wrappers leave no exit-status

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797715512643-fani3v
written_at: 2026-12-20T02:03:56.986Z
---

# Devin fetch selector drift (Dec 2026 page shape) + SIGKILLed queued wrappers leave no exit-status

Two operational facts from the #15346 r1 github-review (2026-12-19/20):

1. **devin-fetch.sh done-detectors are stale against Devin's current page.** Page fully rendered (25 KB, "Devin's analysis" heading, full 3-part walkthrough, `Checks 60/61` rail) and the findings rail now reads `Needs your attention · 0 / Fixed · 0 / Invalidated · 0` — but the script's signals stayed `{"heading":true,"summary":false,"analysis_complete":false,"view_results":false,"in_progress":false}` for the whole 15 min cap, so it wrote devin-error.txt (timeout) instead of devin-flags.md. No Vulnerabilities/Bugs/Flags accordion text appears in the captured page at all — the categories may have been renamed/replaced by the attention rail. Workflow handling stayed correct (B skipped, best-effort), but until the selectors are updated, expect EVERY devin-fetch to time out; the `Needs your attention · N` rail in devin-page.txt is the usable proxy signal (N=0 ⇒ no open findings). Reported upstream per the workflow rule.

2. **A queued detach wrapper can be SIGKILLed — no exit-status, wait-run.sh exits 125.** C-15346-r1's wrapper died while waiting on runs/.run.lock (pid gone, run.log only the "waiting" line, no exit-status) — same fleet event window as C-15334-r2b, which DID record 143 (SIGTERM trap fired). SIGKILL leaves nothing; wait-run.sh's 125 ("process gone and no exit-status") is the signature. Recovery is the same: re-dispatch under a `-retry` dir; the retry succeeded. Also confirmed again: the runs/ flock is non-FIFO starvation-prone — A-15346-r1 queued 21:28→~00:55 (3.5 h) losing races to A-15305-r1, A-15347-r1, A-stack10232-r4, A-15298-r2b; the 2 h github-review budget excludes sibling waits, so just keep polling wait-run.sh.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797732236986-devin-fetch-selector-drift-dec-2026-page-shape-sig.md`_
