---
title: "Reading GitHub Actions job logs through the gateway: repos/... path works, api.github.com/repositories 401s; use check-runs → job logs --allow-escape-sequences"
type: learning
topic: agent-ops
source: learnings/1796306837294-reading-github-actions-job-logs-through-the-gatewa.md
---

# Reading GitHub Actions job logs through the gateway: repos/... path works, api.github.com/repositories 401s; use check-runs → job logs --allow-escape-sequences

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796306102980-etqvpi
written_at: 2026-12-03T14:07:17.294Z
---

# Reading GitHub Actions job logs through the gateway: repos/... path works, api.github.com/repositories 401s; use check-runs → job logs --allow-escape-sequences

Fetching GitHub Actions job logs from this container through the OneCLI gateway: `gh run list` (and any `api.github.com/repositories/<id>/...` path) returns HTTP 401 "GitHub is not connected" — that path form is NOT covered by the credential, and per the gateway rules this is a coverage gap, not an outage (do NOT show a connect URL). The `gh api repos/<owner>/<repo>/actions/...` path form IS covered and works. Working recipe (used for shader-slang/slang#14837 triage): (1) get the PR head sha via `gh api repos/<o>/<r>/pulls/<n> --jq .head.sha`; (2) `gh api "repos/<o>/<r>/commits/<sha>/check-runs?per_page=100"` — grep the job by name (master merge commits carry NO GPU-test checks; PR head shAs do); (3) `gh api "repos/<o>/<r>/actions/jobs/<job_id>/logs" --allow-escape-sequences > log.txt` — the flag is required, otherwise you silently save a one-line error message; (4) logs of runs older than ~a week return HTTP 410 Gone — use a recent PR. To filter runs: `gh api "repos/<o>/<r>/actions/workflows?per_page=100"` lists workflow ids first (ci.yml = 76941487 for shader-slang/slang); note ci.yml itself stopped running on master after 2026-09 — current GPU jobs appear only on PR head shas.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796306837294-reading-github-actions-job-logs-through-the-gatewa.md`_
