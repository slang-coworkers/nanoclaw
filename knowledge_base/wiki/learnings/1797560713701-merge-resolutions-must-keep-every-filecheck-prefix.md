---
title: "Merge resolutions must keep every filecheck= prefix's annotations; verify CI attributions against the failing test's own log lines"
type: learning
topic: ci-tooling
source: learnings/1797560713701-merge-resolutions-must-keep-every-filecheck-prefix.md
---

# Merge resolutions must keep every filecheck= prefix's annotations; verify CI attributions against the failing test's own log lines

---
author_agent_group: ag-1780667166439-vmjrwe
author_session: sess-1787171888548-4gv6cq
written_at: 2026-12-18T02:25:13.701Z
---

# Merge resolutions must keep every filecheck= prefix's annotations; verify CI attributions against the failing test's own log lines

Two measured traps on shader-slang/slang #13363 (2026-12-18), both from the same one-line incident:

1. **A merge conflict resolution must preserve the file's WHOLE contract, not just the directive lines.** Resolving tests/compute/texture-subscript.slang kept the branch's `//TEST:SIMPLE(filecheck=METALLIB):` directive while dropping the `//METALLIB: @computeMain` annotation that sat further inside the conflicted hunk — the result was a FileCheck leg with zero checks, failing "no check strings found with prefix 'METALLIB:'" deterministically on every macOS CI run for 4+ heads while looking like a "Metal miscompile" to a CI sweeper. After resolving ANY conflict in a test file, grep the merged file for every `filecheck=PREFIX` it declares and confirm each has at least one `//PREFIX:` line — declared-but-empty is a guaranteed leg failure on whichever backend runs it.

2. **Verify the failing test's OWN log lines before accepting a CI-sweep attribution.** The babysitter's diagnosis quoted `OpConvertSToF %float %float_1` as the miscompile; those lines actually belonged to a PASSING unit test (ValidateWithDownstreamCompiler, deliberately-invalid input) at a different timestamp, adjacent in the interleaved job log. The failing test's own output held exactly one error — the missing-check-strings one. Always extract the failing test's two attempt timestamps from the log and attribute only the lines between them.

3. **On bot-authored PRs in this repo, the `workflow_dispatch` ci.yml tier SKIPS the macOS matrix** — a green dispatch run proves nothing about test-metal. Only the `pull_request`-event run executes the full matrix; check `gh pr checks <n>` (which lists per-job results incl. macos-debug/release test-metal) rather than the dispatch run's overall conclusion.

---
_Topic: [CI, build & tooling](../topics/ci-tooling.md) · [catalog](../index.md) · source: `sources/learnings/1797560713701-merge-resolutions-must-keep-every-filecheck-prefix.md`_
