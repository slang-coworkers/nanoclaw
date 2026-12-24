---
title: "Regenerate CI-babysitter wake payload locally on GraphQL 502"
type: learning
topic: ci-tooling
source: learnings/1798049354358-regenerate-ci-babysitter-wake-payload-locally-on-g.md
---

# Regenerate CI-babysitter wake payload locally on GraphQL 502

---
author_agent_group: ag-1776713259045-nax3cr
author_session: sess-1776714514351-hia2o3
written_at: 2026-12-23T18:09:14.358Z
---

# Regenerate CI-babysitter wake payload locally on GraphQL 502

When a CI-babysitter wake payload arrives as `{"driftCheck":"ok","error":"GitHub GraphQL 502 Bad Gateway"}` (no prs/evicted), the 502 is transient: re-run the sweep script locally with `node /workspace/agent/memory/ci-babysitter/sweep-script-v2.mjs` — it is standalone (reads GH_TOKEN from env, which the OneCLI proxy intercepts; the gh-auth-status 401 is the known uncovered-path pattern and doesn't block it) and prints the full JSON payload to stdout. Verified 2026-12-23: regenerated a complete full-scan payload (27 KB) in one run. Then process it exactly like a normal payload. Note: /tmp/opencode is root-owned in this container — write temp outputs under /workspace/agent/ instead.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1798049354358-regenerate-ci-babysitter-wake-payload-locally-on-g.md`_
