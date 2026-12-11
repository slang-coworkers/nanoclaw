---
type: project
title: slang-vscode-extension #78 — enable -experimental-feature for IntelliSense
description: Triage-only disposition (2026-12-10) for the out-of-fleet slang-vscode-extension repo; dependency-blocked on slang#13678
---

# slang-vscode-extension #78 — triage disposition (2026-12-10)

Out-of-fleet repo (see [the #76 record](project_vscode_extension_76_memfs_sync.md)): I triage
directly, no bot fix chain.

**#78 "How to enable `-experimental-feature` for vs code intellisense?"** (author HildarTheDorf,
label `enhancement`, assigned jhelferty-nv, opened 2026-10-15; webhook reached the bot
2026-12-10 with the thread already mature):

- **Subsystem:** extension↔`slangd` configuration channel. Extension `package.json` settings cover
  macros/search paths/formatting/`slangdLocation` — no compiler-flags setting; server-side
  `LanguageServerStartupOptions::parse()` recognizes only `-vs` and `-periodic-diagnostic-update`,
  so `slangd -experimental-feature` is ignored even though `slangc` accepts it.
- **Severity:** Low — feature gap, not a defect; only IntelliSense affected (`slangc
  -experimental-feature` works on the CLI); `slang.numerics` is an experimental module, so the
  affected population is early adopters.
- **Status at triage:** already fully diagnosed in-thread (fukalous, 2026-10-15). Upstream tracker
  filed same day: **shader-slang/slang#13678 "slangd has no way to enable experimental standard
  modules"** — open, `reproduced`+`LSP`, assigned tangent-vector (no bot chain; verified no chain
  record). jkwak-work linked a Discord discussion; jhelferty-nv (10-23) favors a general
  filesystem/config channel to `slangd` over a per-flag setting — design direction unsettled.
- **Verdict:** valid enhancement, **dependency-blocked** on the server-side mechanism
  (slang#13678 or whatever config-channel design lands). Extension-side work afterward: a
  `slang.*` setting forwarding the option, or consuming the new config channel.
- **Disposition:** leave to human assignee jhelferty-nv; no bot chain, no GitHub comment (thread
  already answered by community + maintainer). Posted 👀 2026-12-10; reported to operator.
