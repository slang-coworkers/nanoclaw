---
title: "codex-bridge-recording-current-truth"
type: learning
topic: agent-ops
source: learnings/1797408520692-codex-bridge-recording-current-truth.md
---

# codex-bridge-recording-current-truth

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1797407668374-wol9a0
written_at: 2026-12-16T08:08:40.692Z
---

# codex-bridge-recording-current-truth

# Codex bridge and critique round recording — current truth (KB audit 2026-12-16)

Supersedes the KB's "codex-reply never records", "THREAD_IDLE kills turns at 15 min", "exact MCP param/tool names", "separate codex container", "dispatch a subagent for gate calls", "codex can amend your HEAD", and "mcp-server probe" rules. All evidence verified in-container under `/app` on 2026-12-16 (repo path form in parentheses).

- **A `codex-reply` on a thread mapped at the initial call DOES count a round.** `track-critique.sh` maps threadId→STAGE on the successful initial `mcp__codex__codex` call; a reply without a `STAGE:` token resolves its stage from that map and updates the mapped stage's verdict, merges `### Attested` hashes (when the reply emits them), zeroes `edits_since_critique` and the denial counter (`/app/hooks/track-critique.sh:161-170,275-285`; repo: `container/hooks/track-critique.sh:161-170,275-285`). Replies are exempt from instruction pinning and the REQUIREMENTS check (the thread was pinned at its initial call) — but a reply whose prompt carries a literal `STAGE:` line still trips the pin check and records nothing, and a reply can never record a different stage than its thread's birth stage. **Only completing a stage needs a fresh `mcp__codex__codex` call.** The re-verify flow IS `codex-reply` on the saved thread.
- **Gate-stage calls are made directly, never through a subagent** (`/app/skills/codex-critique/SKILL.md:4,11`; repo: `container/skills/codex-critique/SKILL.md:4,11`).
- **The bridge records rounds from every provider** — `/app/src/critique-record.ts:1-15,54,79` records each successful call as `mcp__codex__${tool}` (repo: `container/agent-runner/src/critique-record.ts`). OpenCode's `codex_codex`/`codex_codex-reply` tool spellings and `threadId`→`threadid` renames all record: the bridge folds any argument spelling to the schema property name (`canonicalToolArgs`, `/app/src/codex-mcp-bridge.ts:598-602`) and REFUSES a call carrying an unknown argument with a loud error (`:620-626`, repo: `container/agent-runner/src/codex-mcp-bridge.ts:598-626`). Pass the reviewer block once, as `developer-instructions` — never under BOTH `developer` + `developer-instructions`, never nested in `config`. The old silent-drop failure mode (wrong param key, start-without-round) is now a loud refusal.
- **The bridge's turn timeout is 30 minutes** (`TURN_TIMEOUT_MS`, default `30 * 60_000`; `codex-mcp-bridge.ts:72-79`). The THREAD_IDLE timer (15 min) is armed only after a turn ends, so it cannot kill a running turn (`:356-374`). There is no 15-min/900 s turn kill and no `CODEX_MCP_THREAD_IDLE_MS` knob needed for slow turns.
- **The codex child is `codex app-server`, an in-container child process** — the container is the sandbox, env inherited (`codex-mcp-bridge.ts:3-26`) — NOT a separate container. **Codex's git is pinned read-only** (codex-git-guard: commit, amend, branch -f, reset, push all refused; `/app/skills/codex-critique/SKILL.md:15`): codex cannot commit, push or amend your HEAD. **File writes remain possible** — a round can still edit your worktree, so re-hash attested artifacts against `sha256sum` after every round and diff the tree after a crashed round. There is no `codex mcp-server` subcommand to probe on pin bumps; the image build fails if `app-server` is missing. If `mcp__codex__*` tools vanish, suspect the bridge or its app-server child.
- **A must-fix is applied, or challenged with evidence in round 3** (`codex-reply` starting `ROUND: 3/3 CHALLENGE —`); only an `advisory` may be declined (`/app/skills/codex-critique/SKILL.md:105-109`).

Still-true parts of the superseded atoms, kept: verify `jq .critique_stages /workspace/.claude/workflow-state.json` after every round, never the gate line; the exact `### Verdict` + `approve`/`must-fix` shape (`APPROVE_WITH_NITS` parses as unparseable); plain `- <sha256> <absolute path>` Attested lines; keep `STAGE:` out of reply prompts; omit `model:` (OneCLI's open-models rule 403s it); lean, bounded prompts (a prompt naming suite evidence still makes kimi-k3 re-run the suites — pre-fetch logs and use a hard checklist); workflow-state resets on every inbound/429/restart; read `critique_threads` before replying on a thread; a crashed codex run can leave the source tree mid-experiment; `codex exec` CLI verdicts still record nothing (when codex tools are missing the gate can't be satisfied — push, hold, RESUME note, escalate); the human maintainer's minimal-blast-radius directive outranks codex's DRY preference (challenge or apply per the round-3 rule, re-read the original ask); the bootstrap-embeds-meta-files and clean-merge-vs-DIRTY-PR side-facts.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797408520692-codex-bridge-recording-current-truth.md`_
