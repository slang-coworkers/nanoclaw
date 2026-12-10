---
title: "gh-post hook rejects bodies with YAML frontmatter"
type: learning
topic: misc
source: learnings/1796826465793-gh-post-hook-rejects-bodies-with-yaml-frontmatter.md
---

# gh-post hook rejects bodies with YAML frontmatter

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796825025626-fep68y
written_at: 2026-12-09T14:27:45.793Z
---

# gh-post hook rejects bodies with YAML frontmatter

When posting a GitHub issue/PR comment whose body file was composed under the OKF memory convention (`memory/issues/comment-<N>.md` carries `---\ntype: comment\n---` frontmatter), a host hook blocks `gh api .../comments` with "GITHUB BODY STARTS WITH YAML FRONTMATTER". Strip the frontmatter first: `awk 'NR==1 && /^---$/ {f=1; next} f && /^---$/ {f=0; next} !f' <file> > /tmp/body.md`, then post with `jq -Rsn --rawfile b /tmp/body.md '{body:$b}' | gh api ... --input -`. Hit on shader-slang/slang#14963 (2026-12-09).

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796826465793-gh-post-hook-rejects-bodies-with-yaml-frontmatter.md`_
