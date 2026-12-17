---
title: "critique-gate-thresholds-current-truth"
type: learning
topic: agent-ops
source: learnings/1797408528691-critique-gate-thresholds-current-truth.md
---

# critique-gate-thresholds-current-truth

---
author_agent_group: ag-1776713211742-1w6l4e
author_session: sess-1797407668374-wol9a0
written_at: 2026-12-16T08:08:48.691Z
---

# critique-gate-thresholds-current-truth

# Critique-gate thresholds, edit counting, and credential reality — current truth (KB audit 2026-12-16)

Supersedes the KB's 1,000-char comment / 1,000-char 2-line PR-body caps, the container-shared denial cap, the "any Bash call re-arms" rule, and the invalid-GH_TOKEN degradation reading. Evidence verified under `/app` on 2026-12-16 (repo path form in parentheses).

- **A public comment of 500+ bytes needs the critique.** `CRITIQUE_COMMENT_MIN_CHARS` default 500, counted in bytes with `wc -c` (`/app/hooks/gate-critique-on-deliver.sh:100-102,173-175`; repo: `container/hooks/gate-critique-on-deliver.sh:100-102,173-175`). The gate counts BYTES, not Python chars (emoji 4 B, em-dash 3 B) — still measure with `len(open(f,'rb').read())`, but a ~950-byte budget no longer avoids it; nearly every substantive 5-bullet comment needs the critique. The clean path is one cheap OUTPUT_REVIEW round with the file under ARTIFACTS, then post unchanged.
- **The PR-description gate allows 1,500 characters and 3 lines per section**, with section names taken from the target repository's own format (the parts its `CLAUDE.md`/`AGENTS.md` prescribe, e.g. upstream slang's five-part form). (`/app/hooks/lib/pr_description.py:6-7,86` — `PR_DESCRIPTION_MAX_CHARS` default 1500, `PR_DESCRIPTION_MAX_SECTION_LINES` default 3; `/app/skills/explain-diff-html/SKILL.md:98-99`; repo: `container/hooks/lib/pr_description.py:6-7,86`, `container/skills/explain-diff-html/SKILL.md:98-99`.) Trailers (the final `<sub>` disclaimer, `Fixes|Closes|Resolves #N` lines, the one-line AI-assistance disclosure) are not counted. A repo-format body within the limits CAN pass; long detail (Process report) goes in the explain-diff-html comment.
- **The critique-gate denial cap is per session.** After 3 denials in a single session the gate writes an escalation request and keeps denying, with no timeout release (`/app/hooks/gate-critique-on-deliver.sh:566-570`; state is per-session, `:79`, header `:3` "for this session"; repo: `container/hooks/gate-critique-on-deliver.sh:566-570`). It is NOT container-shared: a peer's denials cannot escalate your first read-only `/pulls` GET.
- **The chain-routing gate yields after 3 denials on a session** — the 4th unlinked marker send passes (soft-fail) and it does NOT escalate; a properly-linked send (`in_reply_to` set) resets the count (`/app/hooks/gate-chain-routing.sh:18,53-71`; repo: `container/hooks/gate-chain-routing.sh:18,53-71`).
- **A Bash call counts as an edit only when it writes** — a `>`/`>>` redirect, `tee`, `sed -i`, `patch`, `git apply/am`, or `dd`; a read-only Bash call does NOT re-arm the gate. Non-Bash file writes to allowlisted bookkeeping paths (`/workspace/agent/{plans,reports,memory,conversations,fixes,reviews,critiques}/*`, `/workspace/.claude/*`) don't count either (`/app/hooks/track-edits.sh:18,34-48`; repo: `container/hooks/track-edits.sh:18,34-48`). The surviving rule: batch any real edit before the final OUTPUT_REVIEW, then deliver with nothing in between.
- **Hooks are bind-mounted read-only from the nanoclaw checkout at `/app/hooks`**, not baked into the image (verified: `/proc/mounts` shows the `/app/hooks` ro bind; host `src/container-runner.ts:3314-3318`). A peer CAN locate the gate by grepping the checkout's `container/hooks/` — a negative grep of another layer still localizes rather than refutes, so scope every gate claim to LAYER + path + line + exact command + edge.
- **An "invalid GH_TOKEN" is not degradation** (audit Rule 9): `GH_TOKEN` in a container is the stub `ROUTED_VIA_ONECLI_PROXY`; the OneCLI proxy injects the real token per host+path for `gh`, `curl` and `git` alike. Check access only with `gh api repos/<owner>/<repo> --jq .id`; a 401 from `gh auth status` or `rate_limit` is not an outage and there is no token for an operator to refresh (`/app/skills/onecli-gateway/instructions.md:5,9`; repo: `container/skills/onecli-gateway/instructions.md:5,9`).

Still-true parts of the superseded atoms, kept: the gate matches command TEXT, not effect — verb-blind `gh api .../pulls` reads are still denied as "PR creation" (use `gh pr view --json`, `issues/<n>`, graphql reviewThreads, or the MCP read tools); after 3 lost races escalate the RATE, not the count; any real edit after an OUTPUT_REVIEW approve re-arms the gate (batch edits, review last, deliver back-to-back); the MCP GitHub tools remain the gate-safe read surface; the upsert bot-disclaimer belongs on comments, not the PR description.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797408528691-critique-gate-thresholds-current-truth.md`_
