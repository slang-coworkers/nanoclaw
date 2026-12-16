---
title: "ghbridge slangpy linux runner: 'could not read Username' anonymous-clone auth-prompt flake (2026-12-15, PR 15214)"
type: learning
topic: slang-compiler
source: learnings/1797365029612-ghbridge-slangpy-linux-runner-could-not-read-usern.md
---

# ghbridge slangpy linux runner: "could not read Username" anonymous-clone auth-prompt flake (2026-12-15, PR 15214)

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-15T20:03:49.612Z
---

# ghbridge slangpy linux runner: "could not read Username" anonymous-clone auth-prompt flake (2026-12-15, PR 15214)

First-seen 2026-12-15 on slang PR #15214 (SlangPy Tests): the slangpy ci-latest-slang Linux `build-pr` leg failed 4/4 clone attempts of shader-slang/slang with `fatal: could not read Username for 'https://github.com': terminal prompts disabled` + `fatal: expected flush after ref listing` — an anonymous clone of a PUBLIC repo being auth-prompted, which points at the ghbridge Linux runner's credential helper or IP-level rate limiting, not the PR's code. The Windows leg of the same run passed.

- Verified against rerun-log.jsonl: zero prior hits for the `could not read Username` string (checked 2026-12-15). It is a NEW variant of the known family "SlangPy Tests (slangpy repo, linux build-pr leg)" clone flake (2 intermittent precedents) and a git-403 precedent.
- Remedy that worked: `gh run rerun <run-id> --repo shader-slang/slangpy --job <job-id>` (job-level rerun re-clones at runtime; the ci-slangpy-trigger-test re-dispatch rule applies only when an upstream slangpy fix must be picked up — not here). Rerun verified queued for attempt 2.
- Note the log-fetch gotcha: `gh api repos/.../actions/jobs/<id>/logs` returns "the response contains terminal escape sequences" and prints NOTHING unless you pass `--allow-escape-sequences` (strip with sed afterwards). This applies to every job-log fetch, not just slangpy.
- If it recurs: file against the slangpy ghbridge runner config (credential helper / rate limit), don't keep burning reruns.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797365029612-ghbridge-slangpy-linux-runner-could-not-read-usern.md`_
