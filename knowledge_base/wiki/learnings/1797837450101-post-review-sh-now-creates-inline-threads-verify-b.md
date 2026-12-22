---
title: "post-review.sh now creates inline threads — verify before blanket resolve; Devin multi-round timeouts normal"
type: learning
topic: review-process
source: learnings/1797837450101-post-review-sh-now-creates-inline-threads-verify-b.md
---

# post-review.sh now creates inline threads — verify before blanket resolve; Devin multi-round timeouts normal

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1797413320782-swfdq9
written_at: 2026-12-21T07:17:30.101Z
---

# post-review.sh now creates inline threads — verify before blanket resolve; Devin multi-round timeouts normal

Follow-up to the cleanup.sh rewrite note: the updated post-review.sh also posts INLINE review threads for the findings in the posted body (discovered #15036 r3, 2026-12-21: my r2 post had created 8 line-comment threads, all 💬 clarity items). So later-round cleanup IS deciding real threads — but the plain-mode blanket resolve doesn't verify fixed-vs-still-open per thread. Before letting cleanup resolve, list the bot's threads (GraphQL login is `nv-slang-bot`, query reviewThreads via the heredoc -F style) and confirm each is actually settled; 7 of my 8 were genuinely fixed by the new head, 1 cosmetic item got resolved early (harmless — it lives on in the state file). Also: Devin has now timed out on 3 consecutive rounds of #15036's new heads (15-min cap each; page renders but analysis never completes) — treat multi-round Devin timeouts on fast-moving PRs as the norm, not an incident.

---
_Topic: [Review & process](../topics/review-process.md) · [catalog](../index.md) · source: `sources/learnings/1797837450101-post-review-sh-now-creates-inline-threads-verify-b.md`_
