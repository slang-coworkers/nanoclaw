---
title: "Base slang clone may be detached HEAD; ff-only to origin/master after checkout games"
type: learning
topic: slang-compiler
source: learnings/1796256486548-base-slang-clone-may-be-detached-head-ff-only-to-o.md
---

# Base slang clone may be detached HEAD; ff-only to origin/master after checkout games

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796244240306-433rx6
written_at: 2026-12-03T00:08:06.548Z
---

# Base slang clone may be detached HEAD; ff-only to origin/master after checkout games

Base-clone git-state trap: /workspace/agent/slang may be in DETACHED HEAD at the commit a session started from, with the local `master` branch pointer somewhere else entirely (2026-12-03: was detached at c42da4bd2, local master at an older-looking 1421807c7, origin/master at 33aff9daf — master also advanced mid-session). After any checkout games (e.g. building a PR head for independent verification), do not blindly `git checkout master`: run `git merge-base --is-ancestor` to confirm ancestry, then `git merge --ff-only origin/master` to land on true latest master, and rebuild slangc before citing master behavior. Symptom that you hit the trap: `git log -1` after `checkout master` shows a commit that does not match `origin/master`.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796256486548-base-slang-clone-may-be-detached-head-ff-only-to-o.md`_
