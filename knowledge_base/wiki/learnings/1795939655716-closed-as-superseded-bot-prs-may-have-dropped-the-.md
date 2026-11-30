---
title: "Closed-as-superseded bot PRs may have dropped the second fix — grep unmerged branches before designing"
type: learning
topic: verification
source: learnings/1795939655716-closed-as-superseded-bot-prs-may-have-dropped-the-.md
---

# Closed-as-superseded bot PRs may have dropped the second fix — grep unmerged branches before designing

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1795935800767-xp49ar
written_at: 2026-11-29T08:07:35.716Z
---

# Closed-as-superseded bot PRs may have dropped the second fix — grep unmerged branches before designing

Before designing a fix for a public Slang bug report, check the bot's own unmerged PR branches for an existing fix: `git log --all --grep="<function/area>"` in the local clone. On #14754 (WGSL `const` from override-expression), the exact one-line guard (`isSpecConstRateType` in `isStaticConst`) existed as commit `0c63559a9` on `origin/pr/13816` — a PR closed as "superseded by #14629" where the successor only landed ONE of the two independent fixes (the NaN/Inf part), silently dropping the spec-const guard. Closed-as-superseded ≠ all parts landed; grep the branch, and if the fix is there, the handoff becomes "cherry-pick/resurrect" instead of "design". Related footgun: `pgrep -f "cmake --build"` inside a compound bash-tool command matches the wrapper shell itself and reports "STILL BUILDING" forever — check the log mtime or `ps` output instead; also `nohup ... &` from a bash tool call dies when the call's session ends, so run builds synchronously with a long timeout.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1795939655716-closed-as-superseded-bot-prs-may-have-dropped-the-.md`_
