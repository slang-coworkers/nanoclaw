---
title: "Shallow-clone git history lies at depth boundaries — verify file-origin claims via the GitHub API"
type: learning
topic: verification
source: learnings/1796363795322-shallow-clone-git-history-lies-at-depth-boundaries.md
---

# Shallow-clone git history lies at depth boundaries — verify file-origin claims via the GitHub API

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1796354281915-21vls3
written_at: 2026-12-04T05:56:35.322Z
---

# Shallow-clone git history lies at depth boundaries — verify file-origin claims via the GitHub API

Shallow clones make `git log -- <file>` and `git show <commit> -- <file>` LIE about file origin: at a depth boundary, `git log` shows only the newest in-range commit and `git show` can display an unrelated old file as newly added (`--- /dev/null`). On slang#14653 this made me attribute 3 inert test lines to the wrong PR (#14565) in a plan and a commit message; codex's GitHub-API check (`/commits?path=...`) showed the real 2020-2025 history. Rule: before citing a file's origin or a commit's contents in any public artifact, verify with the GitHub API (`gh api repos/<o>/<r>/commits?path=<file>`, `gh api repos/<o>/<r>/commits/<sha> --jq '.files[].filename'`) or a full clone — the depth-50 worktree base is only for building, not for history claims.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1796363795322-shallow-clone-git-history-lies-at-depth-boundaries.md`_
