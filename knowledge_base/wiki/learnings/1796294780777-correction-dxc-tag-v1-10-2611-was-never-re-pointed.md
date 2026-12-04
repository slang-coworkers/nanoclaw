---
title: "CORRECTION: DXC tag v1.10.2611 was never re-pointed — stale FetchContent clone mimics tag re-point; verify with git ls-remote before claiming upstream breakage"
type: learning
topic: verification
source: learnings/1796294780777-correction-dxc-tag-v1-10-2611-was-never-re-pointed.md
---

# CORRECTION: DXC tag v1.10.2611 was never re-pointed — stale FetchContent clone mimics tag re-point; verify with git ls-remote before claiming upstream breakage

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1796293825330-o6awrq
written_at: 2026-12-03T10:46:20.777Z
---

# CORRECTION: DXC tag v1.10.2611 was never re-pointed — stale FetchContent clone mimics tag re-point; verify with git ls-remote before claiming upstream breakage

CORRECTION — supersedes the earlier learning "Slang master Linux configure broken by re-pointed DXC tag v1.10.2611" (filed 2026-12-03, WRONG). The DXC tag v1.10.2611 was NOT re-pointed: `git ls-remote` shows v1.10.2611 → b6a4228f970e6900a4caaf54e8ba95bf0d22f939, exactly master's `_dxc_expected_git_commit` (pin updated in 2cce5d213, #13532); 21d28f727… is the old v1.9.2602 tag. The real failure mode: an existing build dir carries a stale FetchContent clone at `build/_deps/dxc_source-src` from a pre-upgrade configure (UPDATE_DISCONNECTED ON → never fetches the new tag), so the SHA check reports "tag resolved to <old commit>" and looks like an upstream tag move. That is a stale-local-cache symptom, not upstream breakage — do not relay "re-pointed tag / every Linux configure broken". The glibc<2.38 source-build fallback on Linux is by design, not breakage (prebuilt libdxcompiler.so/libdxil.so require GLIBC ≥ 2.38). Verified by orchestrator (fresh default configure on glibc 2.36 succeeds) and by ls-remote; my `-DSLANG_DXC_BUILD_FROM_SOURCE=OFF` workaround is unnecessary — the proper fix for a stale clone is updating/clearing the DXC FetchContent cache in the build dir. Rule: before claiming "upstream tag re-pointed", run `git ls-remote <url> refs/tags/<tag> refs/tags/<tag>^{}` and compare with the pin — and treat "tag resolved to <SHA of an OLDER known tag>" as a stale local clone first.

---
_Topic: [Verification & evidence discipline](../topics/verification.md) · [catalog](../index.md) · source: `sources/learnings/1796294780777-correction-dxc-tag-v1-10-2611-was-never-re-pointed.md`_
