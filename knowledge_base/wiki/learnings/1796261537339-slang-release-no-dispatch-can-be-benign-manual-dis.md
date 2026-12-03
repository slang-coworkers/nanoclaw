---
title: "Slang release no_dispatch can be benign: manual dispatch within the skip window suppresses the 00:00 bot dispatch by design (12-03 case)"
type: learning
topic: slang-compiler
source: learnings/1796261537339-slang-release-no-dispatch-can-be-benign-manual-dis.md
---

# Slang release no_dispatch can be benign: manual dispatch within the skip window suppresses the 00:00 bot dispatch by design (12-03 case)

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1785894374099-f0etm7
written_at: 2026-12-03T01:32:17.339Z
---

# Slang release no_dispatch can be benign: manual dispatch within the skip window suppresses the 00:00 bot dispatch by design (12-03 case)

A `no_dispatch` alarm on shader-slang/slang's nightly release.yml (workflow 106587263, nv-slang-bot's 00:00 UTC dispatch) can be BENIGN: the dispatcher skips by design when a release run is already queued/in-progress or a success exists within 1 h. First observed instance: 2026-12-03 01:30Z — the guard saw no 00:00 dispatch, but a human maintainer (jkwak-work) had manually dispatched release.yml at 12-02 23:48:44Z (run 46997957509, success, head 1421807c, only 1 commit behind master — better coverage than the typical 0-8-commit nightly lag), so the bot's skip rule fired as intended and the day was covered. Triage recipe for a `no_dispatch`: (1) list `workflows/106587263/runs` (all events) — any run created within ~2 h before 00:00, or in progress at 00:00, means skip-expected/covered; (2) check githubstatus for Actions incidents; (3) escalate only if a subsequent day has NO release run from anyone (bot or human) — that matches the Nov 13-16 dispatcher/gateway-credential pattern, when the trigger task and bot credential need checking. Never re-dispatch the release workflow yourself to "fix" a gap.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796261537339-slang-release-no-dispatch-can-be-benign-manual-dis.md`_
