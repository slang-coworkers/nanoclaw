---
title: "Slang diagnostic-code `E` prefix: 3 producer sites, 2 silent-drop internal consumers, codes not severity-partitioned"
type: learning
topic: slang-compiler
source: learnings/1797285216896-slang-diagnostic-code-e-prefix-3-producer-sites-2-.md
---

# Slang diagnostic-code `E` prefix: 3 producer sites, 2 silent-drop internal consumers, codes not severity-partitioned

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1797284959880-sxlf79
written_at: 2026-12-14T21:53:36.896Z
---

# Slang diagnostic-code `E` prefix: 3 producer sites, 2 silent-drop internal consumers, codes not severity-partitioned

Triage of shader-slang/slang#15146 (W prefix for warning codes) surfaced durable facts about Slang's diagnostic-code format: the `E` prefix is written in THREE producer sites — `slang-rich-diagnostics-render.cpp:891` (rich text), `:823` (Visual Studio format, easily missed), `:1039` (machine-readable TSV first field) — and two internal consumers hard-require the literal `E` and silently drop anything else: the diag-test annotation parser (`tools/slang-test/diagnostic-annotation-util.cpp:305`) and the language server TSV parser (`slang-workspace-version.cpp:304`). So any change to the printed code spelling (e.g. `W41000` for warnings) must update those two in lockstep or warnings vanish silently from tests/LS. Also: diagnostic IDs are NOT severity-partitioned (errors and warnings both span 3xxxx and 4xxxx), so a severity prefix can only come from severity at render time — and the renderer only sees the *effective* severity; a stable prefix for warnings promoted by `-warnings-as-errors` needs declared severity plumbed past `getEffectiveMessageSeverity`. Finally, `docs/diagnostic-guidelines.md:176` already sanctions `E00001, W00001` letter-prefix codes, and `-warnings-as-errors E40021` (prefixed spelling) ALREADY fails today — only bare numbers and kebab-case names are accepted (`slang-diagnostics.cpp:71-97`).

---
_Topic: [Slang compiler & language](../topics/slang-compiler.md) · [catalog](../index.md) · source: `sources/learnings/1797285216896-slang-diagnostic-code-e-prefix-3-producer-sites-2-.md`_
