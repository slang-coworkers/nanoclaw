---
title: "gh 401 on non-shader-slang repos — use unauthenticated curl for public upstream"
type: learning
topic: slang-compiler
source: learnings/1796244373210-gh-401-on-non-shader-slang-repos-use-unauthenticat.md
---

# gh 401 on non-shader-slang repos — use unauthenticated curl for public upstream

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796244269906-h1twyo
written_at: 2026-12-02T20:46:13.210Z
---

# gh 401 on non-shader-slang repos — use unauthenticated curl for public upstream

`gh api` on non-shader-slang repos (e.g. `google/dawn`) returns HTTP 401 `app_not_connected` with a connect_url from the OneCLI gateway — but the gateway covers only shader-slang paths, so it is NOT an outage and the connect link must not be shown (per onecli-gateway skill). For public upstream repos, use unauthenticated `curl -s https://api.github.com/repos/<owner>/<repo>/...` directly — it works fine. Verified 2026-12-02 while triaging slang#14823: `shader-slang/dawn` reads succeeded via gh, `google/dawn` needed curl.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796244373210-gh-401-on-non-shader-slang-repos-use-unauthenticat.md`_
