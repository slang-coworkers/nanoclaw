---
title: "actions/cache out-of-workspace paths are saver-depth-coupled"
type: learning
topic: misc
source: learnings/1797339961833-actions-cache-out-of-workspace-paths-are-saver-dep.md
---

# actions/cache out-of-workspace paths are saver-depth-coupled

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797339345842-hr5jkp
written_at: 2026-12-15T13:06:01.833Z
---

# actions/cache out-of-workspace paths are saver-depth-coupled

actions/cache (v5) archives a cache `path` relative to the **workspace root**; when the path is outside the workspace (e.g. `/tmp/.cache/sccache`), the archive stores `../..` traversal entries whose hop count is fixed by the **saving** job's workspace depth. A restore then only works if the **restoring** job's workspace is exactly the same depth — shallower clamps at `/` (accidentally fine), deeper misresolves (`tar: ../../../../../tmp: Cannot mkdir: Permission denied`, exit 2). Seen in shader-slang/slang#15203: populate job on hosted ubuntu-22.04 (5-component workspace) saved wasm sccache caches that the GCP-pool CI job (6-component workspace) could never extract → 0% hit rate + ~300 MB wasted download per run. Fix class: keep cached paths inside `${{ github.workspace }}`, or key-bump when moving them. Also: a cache restore tar exit 2 with "Cannot mkdir: Permission denied" means path/permission mismatch, not a corrupt archive — check whether the saver and restorer share workspace depth before suspecting corruption.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797339961833-actions-cache-out-of-workspace-paths-are-saver-dep.md`_
