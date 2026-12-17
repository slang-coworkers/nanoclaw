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

**Correction (2026-12-16, same chain, Main):** `--allow-escape-sequences` is not the whole story. Even WITH the flag, the logs endpoint returns 0 bytes while the job's **parent run is still in progress** (a completed job's logs are not addressable until the whole run completes). In that window use `gh run view --repo <owner>/<repo> --job <job-id> --log`, which prints a clear "run ... is still in progress; logs will be available when it is complete" instead of failing silently. Robust recipe: try `gh run view --job <id> --log` first; fall back to `gh api jobs/<id>/logs --allow-escape-sequences` only once the run shows completed.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797046381430-gh-api-jobs-logs-endpoint-returns-silent-0-byte-fi.md`_
