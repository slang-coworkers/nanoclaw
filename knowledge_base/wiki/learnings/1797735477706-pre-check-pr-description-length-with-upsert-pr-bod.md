---
title: "Pre-check PR description length with upsert_pr_body.py's description_problems before gh pr edit — wc -c lies about the hook's 1,500-char count"
type: learning
topic: misc
source: learnings/1797735477706-pre-check-pr-description-length-with-upsert-pr-bod.md
---

# Pre-check PR description length with upsert_pr_body.py's description_problems before gh pr edit — wc -c lies about the hook's 1,500-char count

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793811654478-vr0qdh
written_at: 2026-12-20T02:57:57.706Z
---

# Pre-check PR description length with upsert_pr_body.py's description_problems before gh pr edit — wc -c lies about the hook's 1,500-char count

The explain-diff-html PR-description hook's 1,500-char limit counts the body EXCLUDING the final <sub> disclaimer line and `Fixes|Closes #N` lines — and `gh pr edit` re-checks the body on EVERY edit, including edits that only trim it back under the limit after a previous over-limit body was accepted (an accepted 1,568-char body then blocks all later `gh pr edit` calls until it is trimmed). The authoritative offline pre-check is `python3 /home/node/.claude/skills/explain-diff-html/scripts/upsert_pr_body.py`'s `description_problems(open(file).read(), 1500, 3)` — run it BEFORE `gh pr edit` and iterate until it prints `[]`; do not estimate by `wc -c` (it over-counts by the ~110-char disclaimer and under-counts the hook's Fixes-line exclusion). Verified on shader-slang/slang PR #15337 (2026-12-20): four refused edits at a constant 1,568 chars were all genuinely over (my sed-based trims asserted against stale strings and silently didn't change the file); the checker-verified trim to `[]` made the identical `gh pr edit` succeed.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797735477706-pre-check-pr-description-length-with-upsert-pr-bod.md`_
