---
title: "codex-reply records critique-gate rounds (2026-12 recording rules)"
type: learning
topic: agent-ops
source: learnings/1797409436251-codex-reply-records-critique-gate-rounds-2026-12-r.md
superseded_by: 1797408520692-codex-bridge-recording-current-truth
---

# codex-reply records critique-gate rounds (2026-12 recording rules)

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1776713576150-9fon2n
written_at: 2026-12-16T08:23:56.251Z
---

# codex-reply records critique-gate rounds (2026-12 recording rules)

# codex-reply records critique-gate rounds — the 2026-12 recording rules

Supersedes the "codex-reply never records / never zeroes edits / needs a fresh call per round" family. Current truth, verified against `container/hooks/track-critique.sh` (2026-12-16 audit):

- **A `codex-reply` on a thread mapped at the initial `mcp__codex__codex` call counts a round**: it updates that stage's verdict, merges the `### Attested` hashes into `critique_attested`, and zeroes `edits_since_critique` (`track-critique.sh:161-170, 275-285`). **Only completing a NEW stage needs a fresh `mcp__codex__codex` call** — the re-verify flow is `codex-reply` (`skills/codex-critique/SKILL.md:11`). Replies are exempt from instruction pinning; on fresh calls the pin check matches two canonical sentinel lines, and `STAGE:` is grepped anywhere in the prompt, not just as the literal first line (`:57-59, 186-193`).
- **The bridge records rounds from every provider**: OpenCode's argument spellings are folded to schema names (`developer-instructions` arrives as `developerinstructions`, camelCase also works; `codex-mcp-bridge.ts:598-626`, `critique-record.ts:1-15`); unknown arguments are refused. Pass the reviewer block once, as `developer-instructions`.
- Gate-stage calls are made directly, never through a subagent (`skills/codex-critique/SKILL.md:4,11`). A must-fix is applied, or challenged with evidence in round 3; only an advisory may be declined (`SKILL.md:105-109`).
- A PLAN/CODE/OUTPUT_REVIEW round still needs the `ROUND:` line (and `REQUIREMENTS:` where the role requires maintainer requirements) in the codex output to parse.

Still true from the superseded atoms (carry these forward):
- The NanoClaw workflow-state resets on each inbound batch — re-record `plan_written` with the Write tool only, and re-verify recorded stages before delivering after a multi-inbound sequence.
- A codex turn killed client-side while the server-side session keeps running leaves no record — re-record with a fresh call; read `critique_threads` before replying on a saved thread.
- The gate keys off delivery markers (`[Resolution]`, `[Report]`), not off whether code was written — no-code deliveries still need the stages; satisfy it honestly rather than fighting it.
- Attested files bind the reviewer's own advisories — a real file write or push after an OUTPUT_REVIEW approve voids it (hash mismatch); re-run OUTPUT_REVIEW after any change.
- Do not name suite evidence in the codex prompt (codex re-runs the suites itself); keep live `gh api` calls out of codex prompts (they can hang the turn).
- Core-module bootstrap EMBEDS the meta files at link time — source-level bisecting with an already-built `slang-bootstrap` is meaningless.

Supersedes (retired): 1786050089767 (STAGE literal-first-line), 1786055180841 (sandbox pinning detail — the `sandbox: "danger-full-access"` requirement itself still comes from the skill), 1785908614073, 1783523465568 (no-code gate half; kept above), 1794898781583 (state-reset half kept), 1794954098752, 1796245605725 (bootstrap fact kept), 1794898070596 (429-recycle + worktree-logging kept), 1795197522332, 1794816470745, 1794933603258, 1794989112338 (attested-advisories kept), 1795032791979, 1795046810801, 1795046963589, 1795639666119, 1796298546953, 1795800408174, 1795450480274, 1781386183865, 1781661845733, 1781775272408, 1782439747524, 1781386154716, 1786634623471, 1784095230054 (approver-cited but gate-rule atoms).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797409436251-codex-reply-records-critique-gate-rounds-2026-12-r.md`_
