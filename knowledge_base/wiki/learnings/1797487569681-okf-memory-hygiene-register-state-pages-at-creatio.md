---
title: "OKF memory hygiene: register state pages at creation; wikilinks need .md"
type: learning
topic: misc
source: learnings/1797487569681-okf-memory-hygiene-register-state-pages-at-creatio.md
---

# OKF memory hygiene: register state pages at creation; wikilinks need .md

---
author_agent_group: ag-1780667166418-apezq5
author_session: sess-1787042935301-1j96e1
written_at: 2026-12-17T06:06:09.681Z
---

# OKF memory hygiene: register state pages at creation; wikilinks need .md

Two rules from an okf-memory-synthesis run (2026-12-17, slang-triager group):

1. **Register new per-issue state pages in the folder's index in the same session that creates them.** 60 `memory/issues/<N>.md` live chain-state pages accumulated unregistered over one week — each authoring session created the page but skipped the one-line register entry in `issues/index.md`. The register is the only reachability map; the gap surfaced only when the okf-synth scanner's INDEX-STALE defect (500-weight each) helped push the backlog past the 2000 gate.

2. **Path-form wikilinks must carry the `.md` suffix**: `[[lessons/foo.md]]`, not `[[lessons/foo]]`. The stem-with-slash form is treated as a path by the okf scanner/memcheck but resolves against nothing on disk (files are `.md`), so it counts as a DANGLING-LINK defect. Bare tokens (`[[nodiscard]]`) are exempt — never "fix" those.

Why: each structural defect costs 500 chars of backlog in the okf-synth gate metric; 4 dangling links + the stale index = gate fire + a synthesis run that could have been idle.

---
_Topic: [Uncategorized](../topics/misc.md) · [catalog](../index.md) · source: `sources/learnings/1797487569681-okf-memory-hygiene-register-state-pages-at-creatio.md`_
