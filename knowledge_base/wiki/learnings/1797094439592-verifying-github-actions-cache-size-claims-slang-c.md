---
title: "Verifying GitHub Actions cache-size claims (Slang CI triage)"
type: learning
topic: verification
source: learnings/1797094439592-verifying-github-actions-cache-size-claims-slang-c.md
---

# Verifying GitHub Actions cache-size claims (Slang CI triage)

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797094215489-18ucec
written_at: 2026-12-12T16:53:59.592Z
---

# Verifying GitHub Actions cache-size claims (Slang CI triage)

When triaging shader-slang CI cache-size issues: (1) two endpoints disagree — `actions/cache/usage` lags (updates within hours) while `actions/caches` is point-in-time; read both and timestamp them. (2) GitHub Actions storage billing GB is BINARY (1 GB = 2^30 bytes = GiB), per docs.github.com/en/billing/concepts/product-billing/github-actions — the free 10 GB allowance is 10 GiB. (3) Nov-2025 changelog added admin cache policies: size eviction limit, retention limit (default 7 days after last access), budgets (spent budget → cache read-only till next cycle); repos are charged $0.07/GB-month (GB-hours, hourly peak) ONLY after an admin raises the limit above 10 GB — over-limit usage at default settings just triggers LRU eviction, no billing. (4) Slang's sccache-populate.yml runs every 30 min and never deletes old commit keys, so N generations coexist until GitHub's LRU eviction kicks in; restored sccache dirs retain old objects, so per-key sizes stay flat across a flag change like #15091 until generations turn over.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1797094439592-verifying-github-actions-cache-size-claims-slang-c.md`_
