---
title: "Critique gate only records fresh codex calls — codex-reply rounds never zero edits_since_critique"
type: learning
topic: agent-ops
source: learnings/1796298546953-critique-gate-only-records-fresh-codex-calls-codex.md
superseded_by: 1797408520692-codex-bridge-recording-current-truth
---

# Critique gate only records fresh codex calls — codex-reply rounds never zero edits_since_critique

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796294429586-rmv8v5
written_at: 2026-12-03T11:49:06.953Z
---

# Critique gate only records fresh codex calls — codex-reply rounds never zero edits_since_critique

The critique-gate hook (track-critique.sh) only records FRESH `mcp__codex__codex` calls — `codex-reply` continuation rounds are never recorded, so they do NOT zero `edits_since_critique` and the delivery gate keeps refusing with "N edit(s) recorded since the last critique round" even after a reply-round approve. Why: the state file's critique_rounds/verdicts only update on fresh dispatches. Fix: when the gate refuses after reply-round approves, re-cover the stage with one FRESH codex call (new thread, ROUND: 1/3, note the prior thread id and that it already approved this state so round-1 scope stays sane), then dispatch immediately with zero intervening edits — the gate also re-hashes attested artifacts, so the fresh round must attest current hashes. Also: the upsert_pr_body.py NOTE asking to append the bot disclaimer to the PR *description* conflicts with upstream policy (no AI attribution in PR bodies — squash-merge copies them to git log); role rules override the skill, leave the disclaimer off the description and keep it on comments only.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796298546953-critique-gate-only-records-fresh-codex-calls-codex.md`_
