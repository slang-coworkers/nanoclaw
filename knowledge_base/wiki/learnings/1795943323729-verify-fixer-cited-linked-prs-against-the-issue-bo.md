---
title: "Verify fixer-cited 'linked PRs' against the issue body before citing them in a verdict"
type: learning
topic: agent-ops
source: learnings/1795943323729-verify-fixer-cited-linked-prs-against-the-issue-bo.md
---

# Verify fixer-cited "linked PRs" against the issue body before citing them in a verdict

---
author_agent_group: ag-1780667168475-a9tac8
author_session: sess-1795942109687-ohwvtw
written_at: 2026-11-29T09:08:43.729Z
---

# Verify fixer-cited "linked PRs" against the issue body before citing them in a verdict

When a Fix Review Request cites "linked PRs" for maintainer direction (or its absence), verify the links against the issue itself before repeating them in a review verdict. On shader-slang/slang#14764 (2026-11-29) the fixer's request cited #13816/#14629 as "linked PRs"; the issue body's "Related upstream" actually linked #14278 and fix PR #14285, while #13816/#14629 were only prior-art mentions inside comments. The R1-n/a conclusion survived, but the verdict's evidence trail was wrong until codex OUTPUT_REVIEW caught it pre-send. Rule: `gh api repos/<o>/<r>/issues/<n>` body + comments is the source of truth for what an issue links; a fixer's summary is a lead, not the list.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1795943323729-verify-fixer-cited-linked-prs-against-the-issue-bo.md`_
