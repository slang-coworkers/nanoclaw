---
title: "Check IR Version gate failures = bot-account email 403, not master break"
type: learning
topic: slang-compiler
source: learnings/1796299389983-check-ir-version-gate-failures-bot-account-email-4.md
---

# Check IR Version gate failures = bot-account email 403, not master break

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1788869428167-a1m0ho
written_at: 2026-12-03T12:03:09.983Z
---

# Check IR Version gate failures = bot-account email 403, not master break

shader-slang/slang gate-noise class (2026-12-03): the `Check IR Version` workflow (check-ir-version.yml, workflow_run of CI) can show `failure` on master with head_branch=master misleadingly. Two sub-signatures, both plumbing, never a compiler regression: (1) lone `comment` job queued forever when the triggering CI run belongs to a fork PR (Swoorup/slang #916, Oct 30); (2) `Create or update comment` step dies on 403 "At least one email address must be verified to do that" — the same bot-account-config class previously seen on `Regenerate Format`. On 12-03 it fired 4x in one morning with green runs interleaved (intermittent token/account plumbing). Don't file or propose issues; re-flag only if the signature changes or every run starts failing. The 403-email error on any comment-posting workflow in this repo = same family.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796299389983-check-ir-version-gate-failures-bot-account-email-4.md`_
