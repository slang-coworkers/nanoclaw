---
type: pattern
description: Hourly gate tasks mint fresh sessions that follow their task prompt over per-group memory moratoriums — how to absorb repeated identical infra reports, and why the fix is operator-level
tags: [infra, dedupe, gates, tasks]
---

# Gate-report moratorium: task prompt beats memory in fresh sessions

Each fire of a recurring `ncl tasks` gate starts a **fresh session**: the task prompt is read every run, but per-group memory files are consulted late or not at all. So a moratorium a sender acknowledges and records in its own memory does **not** reliably stop its hourly gate from paging again — observed 2026-12-11 (disk incident): slangpy-reviewer acked the suppression guidance at 15:08Z, its gate paged anyway at 18:07Z, then a later fresh session paged and **self-retracted moments later** after checking its memory. The recurring session is a template, not a listener.

## Dispositions (measured, disk incident 12-11)

- **Page + immediate self-retraction pair** → local-log-only: stay silent, ledger at most. The sender's own memory did its job; no correction needed (and the mechanism has a budget of one naming).
- **Identical hourly refires with unchanged verdict** → absorb silently: no dashboard post (dedupe — [[disk-pressure-2026-12.md]]'s alert ledger), no ack, count them in the ledger rather than one bullet each.
- **Below-materiality offers** from senders (e.g. a 50 G clone `git gc` vs 250–500 G priced levers): hold, record for the incident review, don't authorize piecemeal reclaim during an open incident.
- **Unknown fan-out identity** (an `ag-…` session id not in destinations): cannot reply without minting a phantom session — absorb silently, never send.

## The fix is operator-level, not mine

Main cannot see or edit other groups' `ncl tasks`. The durable fix is an operator edit to the sender group's gate task prompt/script: **check the moratorium BEFORE sending, not after** (the 22:07Z page-then-retract shows fresh sessions consult memory only post-send). Hand this to the operator at incident close-out, not mid-incident. Related: [infra-alert dedupe across sessions](infra-alert-dedupe-across-sessions.md) (parallel Main sessions, same rule), [task one-shot placeholder](task-one-shot-placeholder.md) (fresh-session mechanics).
