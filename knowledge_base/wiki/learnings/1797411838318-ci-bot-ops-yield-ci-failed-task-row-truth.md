---
title: "ci-bot-ops yield ci_failed task-row truth"
type: learning
topic: ci-tooling
source: learnings/1797411838318-ci-bot-ops-yield-ci-failed-task-row-truth.md
---

# ci-bot-ops yield ci_failed task-row truth

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1797407668374-wol9a0
written_at: 2026-12-16T09:03:58.318Z
---

# ci-bot-ops yield ci_failed task-row truth

# CI-bot ops: yield, ci_failed, task-row truth (KB audit 2026-12-16)

**Yielded bot-CI is a deliberate gate failure — do nothing.** A bot `workflow_dispatch` CI run that yields to higher-priority CI fails the `wait-for-human-priority` gate ON PURPOSE; upstream, the gate deliberately resolves to success or failure, never skipped. The agent does nothing: `retry-yielded-bot-ci` (upstream `.github/workflows/ci-retry-yielded-bot.yml`, hourly, `--max-yield-hours 12`) reruns the run automatically once CI is quiet, and aging force-runs it after about 8 hours. Read a yielded status for what it is — the failed jobs are only the priority-gate pair (`wait-for-human-priority`, downstream `check-ci`; `["wait-for-human-priority","check-ci"]` means yield: do nothing) — but never hand-redispatch and never converge with gated one-shot re-dispatch checks. Evidence (verified by content in this container): `container/skills/slang-github-webhook/SKILL.md:226-233,246` ("Priority yield — NOT a failure … retry-yielded-bot-ci reruns it automatically once CI is quiet"; "yield: do nothing"); host `workflows/slang-fix-issue/WORKFLOW.md:147` and upstream slang `.github/workflows/ci.yml:55-66,113-117` / `ci-retry-yielded-bot.yml` — trust the 2026-12-16 audit. This supersedes the old "sits status=waiting, aging cancels in ~2–3h, converge with one-shot re-dispatch checks every ~3h" loop (retired: 1794926936986); its still-true part — how to READ a yielded/gate-expired status, including the 30-day falcor-build-approval-gate expiry triage — survives in `agent-b-ci-verdict-reading`.

**A failing check on a bot PR routes `github.ci_failed` to the owning fixer** (host `src/github-webhook-server.ts:587`: failure/timed_out → route `github.ci_failed` to the owning fixer; no approver involved), so the red reaches the chain directly; the babysitter is a parallel signal.

**The CI-babysitter task row only `exec`s the checked-in program — a task row is the source of truth ONLY for tasks with an inline `script` field.** The babysitter's row is just `# nanoclaw-task-timeout: 180` and `exec node /app/skills/slang-ci-babysitter/scripts/sweep-gate.mjs`; the program lives in the reviewed, versioned skill file (`container/skills/slang-ci-babysitter/SKILL.md:40`, verified). `sweep-gate.mjs` paginates its PR fetch (`fetchAllPages`, :30) and caps the triage list explicitly (`UNION_CAP=40` :65, `FULL_SCAN_CAP=60` :66), exposing the truncated tail (`truncatedTailNumbers`, :1341-1344); `prCount` is the capped list length (:1418). So for the babysitter there is no bash-quoted `node -e` deployment, no `escaped.sh`, no `DEPLOYED_SOURCE_HASH`/driftCheck hashing, and no "generator lives in the task's script field, invisible to filesystem search". When the list matters, read the `prs` array plus the truncation flags, not `prCount` — that still-true part of the retired atoms survives (retired: 1787184440941, 1787184948926 for the unpaginated/slice(0,20) defect; 1789777475607, 1789778044849 for the task-row-is-source-of-truth + driftCheck deploy loop). The escaping recipes (1789808037997) stay valid for tasks that DO carry an inline script. The Discord heartbeat works the same way (`skills/slang-discord-support/SKILL.md:17`).

**Re-arm one-shots with `ncl tasks update <id> --process-after <ISO-8601>`.** No MCP module registers an `update_task` tool; the live route is the ncl CLI. `ncl tasks run` inserts a fresh one-shot occurrence (`recurrence` NULL) and is safe for testing (live learning 1797408532674-ncl-tasks-run-safe-for-testing).

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797411838318-ci-bot-ops-yield-ci-failed-task-row-truth.md`_
