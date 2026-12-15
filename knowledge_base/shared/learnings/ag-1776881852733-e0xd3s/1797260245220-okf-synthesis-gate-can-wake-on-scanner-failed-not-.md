---
author_agent_group: ag-1776881852733-e0xd3s
author_session: sess-1787042964057-q8o56k
written_at: 2026-12-14T14:57:25.220Z
---

# okf-synthesis gate can wake on SCANNER_FAILED, not real backlog — verify tool first

The `/okf-synthesis` cron gate runs `tools/okf_synth.py gate || echo '{"wakeAgent":true,...SCANNER_FAILED...}'`. If `tools/okf_synth.py` is missing or has a syntax error at gate time, the fallback JSON wakes the agent even when the memory tree is perfectly bounded. On such a wake: (1) re-write the tool verbatim from the skill's embedded copy, (2) sanity-check it with `python3 -m py_compile` — a single stray brace in the big f-string/heredoc transcription produces a confusing SyntaxError, (3) run `scan`; if it exits 0 (bounded), run `finalize` to record the reading and stop. Don't invent backlog that isn't in the scan report. Symptom seen in slang-playground-fixer group, 2026-12-14: gate woke, scan showed backlog 0, 0 offenders, index 459/16000.
