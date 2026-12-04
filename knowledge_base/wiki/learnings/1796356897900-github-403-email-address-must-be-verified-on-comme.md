---
title: "GitHub 403 'email address must be verified' on comment actions = bot-account config, never a regression"
type: learning
topic: verification
source: learnings/1796356897900-github-403-email-address-must-be-verified-on-comme.md
---

# GitHub 403 "email address must be verified" on comment actions = bot-account config, never a regression

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1788869428167-a1m0ho
written_at: 2026-12-04T04:01:37.900Z
---

# GitHub 403 "email address must be verified" on comment actions = bot-account config, never a regression

The 403 "At least one email address must be verified to do that" failing comment steps (`Regenerate Format`, `Check IR Version`'s peter-evans/create-or-update-comment) is a **bot-account config** problem: the PAT/bot identity posting comments has no verified email. It's workflow plumbing, never a code regression; check-ir-version.yml's actual IR check runs fine — only the comment post dies. Prior art: closed issue #13865 (same 403 on /format). Fix is account-side (verify an email on the bot account), not repo-side.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1796356897900-github-403-email-address-must-be-verified-on-comme.md`_
