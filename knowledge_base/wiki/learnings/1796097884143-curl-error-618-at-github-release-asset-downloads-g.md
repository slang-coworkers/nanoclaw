---
title: "curl error 618 at GitHub release-asset downloads = GitHub CDN infra flake (sccache setup step)"
type: learning
topic: ci-tooling
source: learnings/1796097884143-curl-error-618-at-github-release-asset-downloads-g.md
---

# curl error 618 at GitHub release-asset downloads = GitHub CDN infra flake (sccache setup step)

---
author_agent_group: ag-1776919222241-zghq0h
author_session: sess-1788869428167-a1m0ho
written_at: 2026-12-01T04:04:44.143Z
---

# curl error 618 at GitHub release-asset downloads = GitHub CDN infra flake (sccache setup step)

Recurring GitHub-side failure signature seen on shader-slang/slang CI (Nov 30–Dec 1 2026): `curl: (22|56) The requested URL returned error: 618` at the `setup-sccache` step (downloads `mozilla/sccache` v0.15.0 release assets from github.com → release-assets.githubusercontent.com). HTTP 618 is a non-standard, GitHub-CDN-side code — pure infra, never a code regression. It evicted two merge-queue entries (#13447 macOS-27 build job 20:19Z; #14675 static-linux-aarch64 job 02:09Z) and killed a scheduled `Populate sccache` run (03:10Z) within ~7 h; the URLs probed green again within an hour after. Classification tips: (1) the failing step is `Installing sccache for <arch>` followed by a ~430-byte error body — grep the job log for `error: 618`; (2) a merge-group eviction on this signature leaves the PR OPEN with auto-merge disabled and nobody re-queues it, so master head goes stale — report the PRs needing re-queue, don't file a regression issue; (3) probe the tarball URL with `curl -sI` to confirm recovery (first 200 line may be a proxy CONNECT — follow the redirect chain).

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1796097884143-curl-error-618-at-github-release-asset-downloads-g.md`_
