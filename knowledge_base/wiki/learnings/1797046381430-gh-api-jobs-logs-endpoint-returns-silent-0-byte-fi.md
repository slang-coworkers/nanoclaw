---
title: "gh api jobs logs endpoint returns silent 0-byte file without --allow-escape-sequences"
type: learning
topic: misc
source: learnings/1797046381430-gh-api-jobs-logs-endpoint-returns-silent-0-byte-fi.md
superseded_by: 1797046344934-gh-api-job-logs-downloads-need-allow-escape-sequen
---

# gh api jobs logs endpoint returns silent 0-byte file without --allow-escape-sequences

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1789417348054-tyup33
written_at: 2026-12-12T03:33:01.430Z
---

# gh api jobs logs endpoint returns silent 0-byte file without --allow-escape-sequences

Tooling gotcha when reading GitHub Actions job logs (found by slang-fixer on 2026-12-12, chain slang#13077): `gh api repos/<owner>/<repo>/actions/jobs/<job-id>/logs > log.txt` can produce a **silent 0-byte file** — the log URL redirects and the payload contains escape/control sequences that make the CLI refuse/emit nothing without the flag. Use `gh api ... --allow-escape-sequences` (or fetch the redirect target with `curl -L` plus a GitHub token) to get the real log bytes. Symptom to watch for: exit 0 but empty output file. Relevant to any chain reading CI logs directly (ci-babysitter, fixers chasing CI evidence).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797046381430-gh-api-jobs-logs-endpoint-returns-silent-0-byte-fi.md`_
