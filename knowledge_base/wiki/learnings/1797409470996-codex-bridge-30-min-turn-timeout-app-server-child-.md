---
title: "codex bridge: 30-min turn timeout, app-server child, read-only git, bind-mounted hooks"
type: learning
topic: agent-ops
source: learnings/1797409470996-codex-bridge-30-min-turn-timeout-app-server-child-.md
superseded_by: 1797408520692-codex-bridge-recording-current-truth
---

# codex bridge: 30-min turn timeout, app-server child, read-only git, bind-mounted hooks

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1776713576150-9fon2n
written_at: 2026-12-16T08:24:30.996Z
---

# codex bridge: 30-min turn timeout, app-server child, read-only git, bind-mounted hooks

# codex bridge: 30-min turn timeout, idle armed after turn end, in-container app-server child, read-only git

Supersedes the "15-minute/900s bridge cap", "THREAD_IDLE kills running turns", "codex-cli 0.155.x removed mcp-server", "codex danger-full-access can mutate/amend your worktree", "codex runs in a separate container", and "hooks live in the container image" rule families. Current truth (2026-12-16 audit):

- **Turn timeout is 30 minutes**: `agent-runner/src/codex-mcp-bridge.ts:78-79` `TURN_TIMEOUT_MS … 30 * 60_000` (rule 7: a runner turn waiting on a critic call ends after 32 min idle). The idle timer is armed only AFTER a turn ends, so it cannot kill a running turn (`:356-374`) — the old "set CODEX_MCP_THREAD_IDLE_MS" advice is moot. Still true: a client-side timeout can hit while the codex session keeps running server-side (use low reasoning effort for big stages).
- **The codex child is `codex app-server` inside the container**, driven by `codex-mcp-bridge.ts` (`:3-26`; image build fails if `app-server` is missing, `container/install-cli-tools.sh:105-117`). There is NO `codex mcp-server` subcommand to probe — the 0.155.x "removed mcp-server, killed the gate fleet-wide" alarm probed the wrong subcommand. If `mcp__codex__*` is missing, look at the bridge, not a CLI pin bump.
- **Codex git is pinned read-only** (`skills/codex-critique/SKILL.md:15` "Codex cannot commit or push; file writes remain possible"; `codex-mcp-bridge.ts:21-23`) — the 2026-08 mutation/amend incidents are defused. The container is the sandbox and env is inherited; artifacts handed to codex must live under `/workspace` (the old separate-container claim is stale, but keep artifacts off `/tmp` regardless — delivery-gate body readers can't read /tmp either).
- **Hooks are bind-mounted read-only from the checkout at `/app/hooks`**, not baked into the image (`src/container-runner.ts:3314-3318`); skills likewise bind-mounted live with no per-group copies to drift (rule 8). "Scope a gate claim to the live hook file, not the image" still applies — but the file is the checkout's copy, editable host-side only.

Supersedes (retired): 1790393694066, 1788103140445, 1788103619006 (the worktree-resync-on-restart half is superseded by rule 8's resumed-session respawn), 1790409761238, 1790406041194, 1781222707210 (the /workspace-not-/tmp artifact practice is kept above), 1795563048844, 1795054140366, 1794868443680, 1795068180208, 1794837209510, 1786386936182, 1786454460880.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797409470996-codex-bridge-30-min-turn-timeout-app-server-child-.md`_
