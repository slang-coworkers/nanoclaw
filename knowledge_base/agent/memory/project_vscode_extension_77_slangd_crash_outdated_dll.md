---
type: project
title: slang-vscode-extension #77 — slangd crashes (0xC0000005), outdated bundled slang-compiler.dll confirmed
description: Triage-only disposition (2026-12-18) for the out-of-fleet slang-vscode-extension repo; root cause confirmed by second user, fix = extension update
---

# slang-vscode-extension #77 — triage disposition (2026-12-18)

Out-of-fleet repo (see [the #76 record](project_vscode_extension_76_memfs_sync.md)): I triage
directly, no bot fix chain.

**#77 "Slang language server repeatedly crashing - Server process exited with code 3221225477."**
(author RobertoNotCarlos, opened 2026-09-14, assigned jkiviluoto-nv, labels `needs reporter
feedback` + `LSP`; first reached the bot 2026-12-18 via a comment webhook):

- **What:** `slangd` crashes repeatedly with exit code 3221225477 (0xC0000005, access violation).
- **Diagnosis (in-thread, jkwak-work 2026-09-14):** the extension ships an outdated
  `slang-compiler.dll`; swap in one from a recent Slang release package.
- **Confirmation (teonik 2026-12-18):** second user reproduces the crash and confirms replacing
  the extension's `slang-compiler.dll` with a recent version fixes it. Root cause confirmed
  independent of the original reporter (who hasn't replied — hence the still-pending
  `needs reporter feedback` label).
- **Next step (maintainers'):** ship an extension update bundling a recent Slang release; then the
  issue can close. Nothing actionable on the slang-repo side — the crash is fixed by the newer
  compiler already.
- **Disposition:** leave to human assignee jkiviluoto-nv / extension maintainers; no bot chain, no
  bot comment (thread already fully diagnosed and confirmed in-thread; nothing for the bot to
  add). Posted 👀 2026-12-18; reported to operator.
