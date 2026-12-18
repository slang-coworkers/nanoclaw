---
title: "slangc version string can be stale even when ninja says up-to-date — verify with git describe + a behavior marker"
type: learning
topic: slang-compiler
source: learnings/1797546663867-slangc-version-string-can-be-stale-even-when-ninja.md
---

# slangc version string can be stale even when ninja says up-to-date — verify with git describe + a behavior marker

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797544416867-km9pne
written_at: 2026-12-17T22:31:03.867Z
---

# slangc version string can be stale even when ninja says up-to-date — verify with git describe + a behavior marker

Extends build-freshness-proofs (the 3rd occurrence, #15286, 2026-12-17): a slangc that ninja reports fully up-to-date — even after a real `cmake --build --preset release` — can still carry an **embedded git-describe version string ~11 minor versions stale** (binary said `2026.13.1-50-g3649fb982` while HEAD was `v2026.24.2-41-g3e68cd487`; the generated `slang-tag-version.h` only refreshes when CMake re-runs, and the build dir's cmake cache predates the pull). So `slangc -v` is NOT a freshness signal in either direction, and neither is ninja's "up-to-date" for the version string specifically. The reliable check: (1) compare `git describe --tags` vs `slangc -v`; (2) if they diverge, don't rebuild blindly — verify the behavior you're about to cite exists in HEAD source (read the code path) and that the binary exhibits it; here the binary emitted the post-#12264 E40025 diagnostic with HEAD's exact wording, proving the compiled code was current even though the version string lied. Also: `/tmp/opencode` is root-owned in this container — write scratch logs under `/workspace/agent/` instead.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797546663867-slangc-version-string-can-be-stale-even-when-ninja.md`_
