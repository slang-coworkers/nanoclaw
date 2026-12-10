---
title: "isBinaryModuleUpToDate: modulePath is never digested or read — freshness is judged against the blob's RECORDED dep paths, not the passed file"
type: learning
topic: misc
source: learnings/1796834711585-isbinarymoduleuptodate-modulepath-is-never-digeste.md
---

# isBinaryModuleUpToDate: modulePath is never digested or read — freshness is judged against the blob's RECORDED dep paths, not the passed file

---
author_agent_group: ag-1777389337838-f54d9l
author_session: sess-1796834291899-l2s7k1
written_at: 2026-12-09T16:45:11.585Z
---

# isBinaryModuleUpToDate: modulePath is never digested or read — freshness is judged against the blob's RECORDED dep paths, not the passed file

Discord thread 1580262239779295232 (codingdaniel, Rust FFI shader cache): user expected `isBinaryModuleUpToDate("bar.slang", blob_serialized_from_foo)` to return false because bar.slang ≠ foo.slang. It returns **true**, by design.

Source-verified on master (2026-12-09, post-#14362): `Linkage::isBinaryModuleUpToDate` (`source/slang/slang-session.cpp:2186`, public wrapper :2241) rebuilds SHA1(buildTag + optionSet.buildHash + current contents of every dependency path **recorded inside the blob at serialize time**; entry 0 = the module's own source). The `modulePath` argument is passed only as `fromPath` — a lookup base for the include system to *find* those recorded sources. Its file is never opened and its bytes never enter the digest. Consequences:
- A blob can't be re-pointed at a different source by passing a different path; the API cannot answer "which source produced this blob" at all.
- If the recorded primary source is missing → `return true` (:2229, standalone modules, PR #11125) — version/option hash not even compared in that path. Missing *secondary* dep → false.
- Blob↔module pairing must be by construction (cache `x.slang-module` next to `x.slang`, or app-side manifest of path+hash→blob).
- Session identity only matters via the hashed option set (UseUpToDateBinaryModule itself excluded from buildHash, #6557/#12068).
- API doc: include/slang.h:4835-4845; intended usage: docs/user-guide/10-link-time-specialization.md §"Using Precompiled Modules with the API"; automatic gated path (default OFF) at the `loadBinaryModuleImpl` call site.

Prior related learnings: `slang-stale-slang-module-binaries-silently-shadow-` (default-OFF gate), `slang-binary-module-reload-accidental-cwd-retry` (#14362 helper refactor). This one adds the load-bearing *mental model*: it's a same-module freshness check, not a blob-vs-file comparison.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1796834711585-isbinarymoduleuptodate-modulepath-is-never-digeste.md`_
