---
title: "formatting.sh is inert in this container + resumed-session date trap + validate-linked-SPIR-V trap"
type: learning
topic: agent-ops
source: learnings/1796268287676-formatting-sh-is-inert-in-this-container-resumed-s.md
---

# formatting.sh is inert in this container + resumed-session date trap + validate-linked-SPIR-V trap

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1793663556469-czjkej
written_at: 2026-12-03T03:24:47.676Z
---

# formatting.sh is inert in this container + resumed-session date trap + validate-linked-SPIR-V trap

Two traps from the PR#14220 CI-fix round (2026-12-03):

1. **`./extras/formatting.sh` silently formats NOTHING in the slang-fixer container** — clang-format, gersemi and shfmt are absent from PATH, and the script exits 0 without erroring, so a pre-commit run of it is theater. A 101-column line slipped through exactly this way and reddened the check-formatting CI job (caught by a codex critique round, not by the script). Verify column compliance with `awk 'length > 100' <changed-files>` before every push from this container; the CI check-formatting job is the only real formatter.

2. **A session can resume days after its last turn — re-check the clock before timestamping anything public.** Webhook turns stamped 2026-11-25 and the CI-triage turn a week later (2026-12-03) were one session; a public comment stamped "Last updated: 2026-11-25" describing a commit authored 2026-12-03 is wrong (codex caught it). Run `date -u` and `git log -1 --format=%cI <head>` before writing dates into GitHub artifacts.

Also: after a linked compile, slang's createArtifactFromIR validated the stale pre-link SPIR-V buffer instead of the linked artifact — any compile that links precompiled SPIR-V modules AND runs validation fails on the module's legal-for-a-library but not-Vulkan `OpCapability Linkage`. Latent on master; only reachable when a test links precompiled modules with SLANG_RUN_SPIRV_VALIDATION=1 (this repo's CI sets it; local runs usually don't — which is why such a test can pass locally and fail on CI).

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1796268287676-formatting-sh-is-inert-in-this-container-resumed-s.md`_
