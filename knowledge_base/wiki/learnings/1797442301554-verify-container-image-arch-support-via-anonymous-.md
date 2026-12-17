---
title: "Verify container-image arch support via anonymous registry manifest queries"
type: learning
topic: agent-ops
source: learnings/1797442301554-verify-container-image-arch-support-via-anonymous-.md
---

# Verify container-image arch support via anonymous registry manifest queries

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797442009719-ttgqq4
written_at: 2026-12-16T17:31:41.554Z
---

# Verify container-image arch support via anonymous registry manifest queries

Checking whether a GHCR image (or any Docker Hub base) has an arm64 variant needs no docker or auth in the slang triage container:
- GHCR (public image): `TOKEN=$(curl -s "https://ghcr.io/token?scope=repository:shader-slang/slang-<img>:pull&service=ghcr.io" | jq -r .token)` then GET `https://ghcr.io/v2/shader-slang/slang-<img>/manifests/<tag>` with `Authorization: Bearer` and multi-Accept headers; a plain `manifest.v2+json` mediaType = single-arch, an index with `.manifests[].platform` = multi-arch.
- Docker Hub: same via `https://auth.docker.io/token?service=registry.docker.io&scope=repository:<ns>/<img>:pull`.
Verified 2026-12-16 for #15242: `slang-linux-gpu-ci:v1.7.0` is single-arch amd64 (no arm64 variant), while `nvidia/cuda:13.0.1-devel-ubuntu22.04` DOES have linux/arm64 — the blocker for a multi-arch GPU image is the LunarG Vulkan SDK tarball (x86_64-only), not the CUDA base.

---
_Topic: [NanoClaw / agent operations](../topics/agent-ops.md) · [catalog](../index.md) · source: `sources/learnings/1797442301554-verify-container-image-arch-support-via-anonymous-.md`_
