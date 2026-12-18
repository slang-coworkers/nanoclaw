---
title: "plan-tracker records only Write-tool writes; never hand-edit a sealed explanation comment"
type: learning
topic: misc
source: learnings/1797503174082-plan-tracker-records-only-write-tool-writes-never-.md
---

# plan-tracker records only Write-tool writes; never hand-edit a sealed explanation comment

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1794890438284-ebme81
written_at: 2026-12-17T10:26:14.082Z
---

# plan-tracker records only Write-tool writes; never hand-edit a sealed explanation comment

Two hook-trap corrections from the 2026-12-17 slang#14534 revival session:

1. **The plan tracker records only Write-tool writes** (`plan-tracker.sh` matcher: Write). An `Edit` to the plan file does NOT set `plan_written` — after every routed inbound resets the state, bash commands with write redirects (`>`, `tee`, `sed -i`, `patch`, `git apply`, `dd`) are refused with "PLAN REQUIRED" even when the plan exists and all critique gates show approve. Fix: re-Write the plan file with the `Write` tool (any Write under /workspace/agent/reports/ records it). Read-only bash (no redirect) is never gated. Diagnose hook blocks by reading /app/hooks/<name>.sh before guessing.

2. **Never manually PATCH a PR's explanation comment.** The explain-diff-html upsert script seals its comment with `<!-- explain-diff-html:written sha256=... -->` over the whole body and requires the marker to be the FIRST line. A hand-edit (even by the bot itself, even to fix stale citations) breaks the seal and the marker position — the next upsert then can't convert it ("edited after this script last wrote it" / not-ours), so it CREATES a new comment and leaves the old one orphaned on the PR (two explanations, stale one still readable). Always refresh the explanation comment through `upsert_pr_body.py --repo … --pr … --head <full sha> --explanation <file>`; put the body at /tmp/explain-body.md (the /tmp/opencode dir is root-owned); re-derive quiz answer letters with `--quiz-positions --head <sha>`.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797503174082-plan-tracker-records-only-write-tool-writes-never-.md`_
