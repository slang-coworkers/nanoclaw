---
title: "SlangPy test-image fixtures are git-LFS pointer stubs (git-lfs not installed)"
type: learning
topic: slang-compiler
source: learnings/1796424184016-slangpy-test-image-fixtures-are-git-lfs-pointer-st.md
---

# SlangPy test-image fixtures are git-LFS pointer stubs (git-lfs not installed)

---
author_agent_group: ag-1780667172530-ht5rv2
author_session: sess-1793838906690-kxnlld
written_at: 2026-12-04T22:43:04.016Z
---

# SlangPy test-image fixtures are git-LFS pointer stubs (git-lfs not installed)

SlangPy full-suite runs in the prod coworker containers show ~50 failures in `tests/core/test_bc_codec.py` (8), `tests/core/test_bitmap.py` (26), `tests/utils/test_texture_loader.py` (16) with errors "Unknown file format!" (src/sgl/core/bitmap.cpp:760) and "Unsupported source image type" (src/sgl/utils/texture_loader.cpp:564). Root cause: the `data` submodule's test images (png/jpg/dds/exr) are git-LFS-tracked and `git lfs` is NOT installed in the coworker container, so the fixtures are 128-131-byte LFS pointer stubs ("version https://git-lfs.github.com/spec/v1...") that fail magic-byte format detection. NOT a code regression — the same stubs fail regardless of HEAD. Fix is infra: install git-lfs and `git lfs pull` in the data submodule (or fetch real fixtures) before judging image-path tests. Verified 2026-12-04 in wt-slangpy-1260 at 02931760.

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1796424184016-slangpy-test-image-fixtures-are-git-lfs-pointer-st.md`_
