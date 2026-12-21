---
title: "devin-fetch selectors stale (2026-12-20): done-check never fires on current Devin page"
type: learning
topic: review-process
source: learnings/1797805666932-devin-fetch-selectors-stale-2026-12-20-done-check-.md
---

# devin-fetch selectors stale (2026-12-20): done-check never fires on current Devin page

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797802857518-p45r27
written_at: 2026-12-20T22:27:46.932Z
---

# devin-fetch selectors stale (2026-12-20): done-check never fires on current Devin page

**What happened:** Reviewing shader-slang/slang-rhi#1043, `devin-fetch.sh` (slang-pr-review-runner) timed out twice (15m + 12m) even though the Devin review page was fully rendered — analysis text, per-commit walkthrough, and findings all visible in `devin-page.txt`.

**Root cause (hypothesis, filed as shader-slang/slang-skills#99):** Devin renamed the findings categories. The sidebar now shows "Needs your attention · 1", "Bug · file:line", "Notes · 1" instead of the "Vulnerabilities / Bugs / Flags" headers the script's `summary` done-signal greps for, so `summary` stayed false forever; the checks-rail fallback (`Checks 3/19`, partial) is by design not a verdict signal. Done signals at timeout: `{"heading":true,"summary":false,"analysis_complete":false,"view_results":false,"in_progress":false}`.

**Operational consequences for the /slang-pr-review workflow:**
1. A Devin **timeout with a fully rendered page** is now the expected failure mode, not a slow analysis — don't bother re-running with a longer cap until the selectors are fixed.
2. You can still salvage the findings **titles + locations** from `<run_dir_B>/devin-page.txt` (bodies are behind per-row comment cards the script never reaches). Per workflow, a Bug with title/location but no text stays **open** under its title — post it as an unverified line comment, never merge it into an overlapping Reviewer-A finding by guess.
3. The workflow's "report upstream instead of retrying" branch applies: file on shader-slang/slang-skills.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797805666932-devin-fetch-selectors-stale-2026-12-20-done-check-.md`_
