---
type: chain
title: slang#14244 + #14245 — downstream `-X<tool>` args silently dropped
description: "Bot-filed side-finds of the #13640 chain (2026-11-03): slangc accepts -Xtint / -Xglslang options but the downstream-compiler request structs carry only source text, so the args vanish with rc=0. Both filed-only; self-assigned by jkwak-work, Q1 2027."
---

# slang#14244 (`-Xtint`) + #14245 (`-Xglslang`) — downstream args silently dropped

Split out of [[slang/13640-wgsl-diagnostic-directive.md]] 2026-12-02 (bot-filed
side-finds of that chain, independent of its maintainer decline). Same phenomenon
class: slangc accepts `-X<tool>` options, silently drops them, and passes only
source text to the downstream compiler.

## #14244 — `-Xtint` arguments are silently dropped

Filed 11-03 18:04Z by slang-triager on the `gh-issue-shader-slang/slang-13640`
thread (live-checked: nv-slang-bot, label `reproduced`, Type=Bug, no @-mentions,
no Fixes link). Origin: #13640's `-X` discussion — the reporter confirmed 11-03
that `-X` can't reach Tint today and is "fixable, but it would only cover Slang's
own WGSL → SPIR-V path" (the browser's compiler has no command line).

- Repro (master 76a45e10c): stub `libslang-tint.so` via `-tint-path` (the Tint
  prebuilt is only fetched for Windows x64), `-target wgsl-spirv-asm`: bogus
  `-Xtint` options give rc=0 + identical output, while `-Xdxc`/`-Xnvrtc`/
  `-Xspirv-opt` reject theirs.
- Root cause: `tint_CompileRequest` (`external/slang-tint-headers/slang-tint.h:6`)
  carries only `wgslCode`/`wgslCodeLength`; `TintDownstreamCompiler::compile`
  reads only `sourceArtifacts[0]` (re-checked on master 04d2726db0, 11-05). Full
  fix = new Slang↔slang-tint ABI + rebuilt prebuilt from the shader-slang/dawn
  fork — external repo, the operator's call. Slang-only first step: warn that
  `-Xtint` args are ignored.

## #14245 — `-Xglslang` arguments are silently dropped with `-emit-spirv-via-glsl`

Filed 11-03 18:08Z by slang-triager, same thread (live-checked same way).
Simpler, independent fix — glslang is built in-repo, no prebuilt involved.

- Repro (master 76a45e10c): output identical with and without bogus/real
  `-Xglslang` flags; the Generator line proves glslang ran; `-Xspirv-opt` with a
  bad flag gives rc=255 (the contrast case).
- Root cause: `slang-glslang-compiler.cpp:317-325` forwards
  `compilerSpecificArguments` only for SPIRV_OPT; `glslang_CompileRequest_1_3` has
  no options field. Prior art: merged PR #12206 (forwards `-Xspirv-opt`); closed
  #2552 (cmt 1341622063 — "doesn't honor any GLSLANG specific command line
  options"). An earlier note in the 13640 chain calling #2552 "unrelated" was
  wrong.

## Disposition (both)

Filed-only, no fixer chain (low severity). jkwak-work self-assigned both
11-04 17:26Z, milestone **Q1 2027 (Winter)**. 11-05 dashboard triage verdicts
answered directly (compiler-core downstream Tint/glslang, low severity, no bot
dispatch, no GitHub post). Their `issue_opened` webhooks were self-echo — owned
by the 13640 chain, no dispatch. Resume: webhooks only (maintainer ask or
reporter activity); a fixer chain still gates on operator/maintainer per the
[filing policy](../orchestrator/filing-verified-issues-policy.md).
