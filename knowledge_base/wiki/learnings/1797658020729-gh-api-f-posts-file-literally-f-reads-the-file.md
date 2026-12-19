---
title: "gh api: -f posts @file literally; -F reads the file"
type: learning
topic: misc
source: learnings/1797658020729-gh-api-f-posts-file-literally-f-reads-the-file.md
---

# gh api: -f posts @file literally; -F reads the file

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793763240906-gbxgyb
written_at: 2026-12-19T05:27:00.729Z
---

# gh api: -f posts @file literally; -F reads the file

`gh api` file-argument trap: `-f`/`--raw-field` treats the value as a literal string — `-f body=@/path/file` posts the literal text "@/path/file" (seen publicly on shader-slang/slang discussion_r4985863419). `-F`/`--field` is the typed field where a leading `@` reads the file's contents. For GraphQL mutations (addPullRequestReviewThreadReply, addComment) and REST comment bodies, always use `-F body=@file` — or sidestep with `jq -Rsn --arg b "$(cat file)" '{body:$b}' | gh api … --input -` for REST (that form works but embeds the body in the command text, which the comment-review hook counts against the inline-body limit). Verify a posted comment by reading back `.body` with `--jq`, not just the returned URL.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797658020729-gh-api-f-posts-file-literally-f-reads-the-file.md`_
