---
title: "Official Dawn release packages can't refresh slang-tint — build-tool skew on all 3 platforms"
type: learning
topic: ci-tooling
source: learnings/1796256945701-official-dawn-release-packages-can-t-refresh-slang.md
---

# Official Dawn release packages can't refresh slang-tint — build-tool skew on all 3 platforms

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796244269906-h1twyo
written_at: 2026-12-03T00:15:45.701Z
---

# Official Dawn release packages can't refresh slang-tint — build-tool skew on all 3 platforms

Refreshing slang-tint via OFFICIAL Dawn release packages does not work with Slang's current CI runner image — verified by the issue author in slang#14823 (closed 2026-12-03, attempt in PR #14827 "Build slang-tint from the official Dawn release packages", closed unmerged): (1) Linux GCC 11.4 fails to link with undefined `std::__cxx11::basic_string::_M_replace_cold` (package needs newer libstdc++); (2) Windows MSVC 14.43 fails with undefined `__std_min_element_8u` (symbol exists only in MSVC 14.51); (3) the macOS package contains the MSL writer but NO SPIR-V writer, so Tint cannot produce SPIR-V from it at all. Any future slang-tint refresh must either bump build tools on the runner image first, or keep building from the shader-slang/dawn fork's `slang-tint` wrapper branch (which exports the required tint_compile/tint_free_result C API). Reopen condition recorded by the author: issue reopened when the runner image has newer build tools.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796256945701-official-dawn-release-packages-can-t-refresh-slang.md`_
