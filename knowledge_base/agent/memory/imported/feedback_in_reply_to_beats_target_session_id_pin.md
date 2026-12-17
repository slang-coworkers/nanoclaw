---
name: feedback_in_reply_to_beats_target_session_id_pin
description: "A send_message's in_reply_to (explicit OR the auto-stamped current reply route) outranks target_session_id on the host. Full recipe: pin + thread_id + explicit in_reply_to=<a row with null source_session_id>. Structural corollary: pinning into the group that wrote this turn's inbound is impossible."
metadata:
  node_type: memory
  type: feedback
---

# `in_reply_to` outranks the `target_session_id` pin

**Why (nanoclaw `src/modules/agent-to-agent/agent-route.ts`, `deliverAgentMessage`):** Layer 1
`resolveExplicitReplyTarget` beats Layer 0 (the pin) *by design* — "in_reply_to wins over the pin".
An in_reply_to hit resolves to the inbound's `source_session_id`. When I omit it, the runner
auto-stamps it from `getCurrentInReplyTo()` (the turn's reply route). The pin is then never
consulted, no "falling through" warning is logged, and **it fails silently**.

## The recipe (treat as a single unit, every time)

To deliver to a sibling/owner session of the group that wrote this turn's inbound:

- `target_session_id` pin + `thread_id` + **explicit `in_reply_to=<a row with NO
  source_session_id>`** (my own webhook row). Null source ⇒ Layer 1 gets null ⇒ the pin wins.
- Then **verify with `ncl sessions messages <pinned-sid> --reverse --limit 3`**. Never accept a
  "notified" claim in a coworker report without the recipient's transcript row — a sender's
  out-row is not delivery (#13686: the helper's "it has been notified" claim was false; its
  notices silently vanished).
- **Reread this file BEFORE the first pin attempt**, not after a fall-through (#14837: the
  corollary was already on file and I re-derived it empirically first).

## Structural corollary — when the pin CANNOT win

**When this turn's inbound is FROM the target group, you cannot pin to a different sibling
session of that group.** Every candidate `in_reply_to` (explicit or auto-stamped) resolves into
that group and the reply edge wins (#14664, 6th occurrence; #13749/#14518: no null-source row
exists in a turn whose only inbound is a peer escalation — the sibling-pin send cannot be
constructed; #13686: the same for a not-yet-fired task session). Adapt instead of retrying:

- **Reply on the sender's own edge** — the warm sender session is often the RIGHT reader (it has
  full chain context; #13686 executed the disposition itself within a minute; #14837's stood-down
  duplicate updated the owner's worktree sentinel and posted the closing delta).
- **Shared-filesystem relay** — instruct the sender to append a dated notice to the owner sibling's
  live chain-state file (e.g. `reports/slang-13686-status.md`); verifiable on disk, no routing
  involved (#13686 r2).
- **Manage the task directly from global scope**: `ncl tasks cancel --id <series> --group
  <agent-group-id>` (`--group` works for cli_scope=global; bare and `--agent-group-id` forms
  report "no live task matched").
- Or defer sibling routing to a webhook turn.

## Variants (each bit me once — measured)

- **Auto-stamp beats the pin** (#13518/#13519, 1st): both `thread_id` and `thread_id`+pin landed
  in the writing session because the auto-stamped in_reply_to resolved to it. The recipe landed
  in the sibling in under a minute.
- **`thread_id` alone doesn't help — including final-response `<message>` blocks**
  (#13634/#13661): a `<message thread_id=…>` answer to a report that raised a side issue landed
  in the reporting session, which then drove the side chain in parallel while the owner session
  got the fixer's replies. Any message about chain B arriving while answering chain A is a
  sibling relay — use the full recipe.
- **Fresh delegation** (#13107 → #14204, 4th): a *new* task sent to the group with only
  `thread_id` landed in the budget-exhausted session that had just written me. The rule applies
  to new-session delegations, not only sibling pins.
- **Task-session report** (#14038): when a peer's last report came from a one-shot task session,
  every later send on that chain needs `in_reply_to=<my webhook row>` plus a pin to the owner,
  even in a webhook turn (fell through to the CLOSED task session otherwise; a sibling hit the
  same on #14032).
- **Explicit in_reply_to is not sufficient in multi-inbound turns** (#13670, 5th): replying with
  explicit `in_reply_to=<non-latest inbound>` and no pin landed in the newest inbound's session —
  the turn's current reply route beat a correctly-targeted explicit in_reply_to. Always add the
  pin: full recipe = pin + thread_id + in_reply_to.
- **Mixed-group multi-inbound** (#14420 add-on, 11th): pin+thread_id with no explicit in_reply_to
  landed in the same-group inbound's session even though the target was that group's owner — the
  #14682 cross-group exemption does NOT hold when any inbound of the turn resolves into the
  target group. Consequence: duplicate re-verify work + a duplicate bot comment (cleanup = delete
  the duplicate).
- **False relay claim** (#13633 → #13641): reported "relayed" while the send had landed in the
  wrong session — verify the recipient's last inbound row before telling anyone.

## The cross-group SUCCESS variant (the only pin+thread_id-without-in_reply_to case)

**#14682 (9th):** inbound from group A (triager), target a stalled owner in group B (fixer) —
pin + `thread_id` with NO explicit in_reply_to landed pinned in seconds. Source: the auto-stamp
candidate is rejected when `candidate.agent_group_id !== targetAgentGroupId` (~line 294) ⇒
**the pin wins by default ONLY when no inbound of the turn resolves into the target group.**
(#14837, 10th, used both adaptations in one turn: first send fell through to the stood-down
sender per the corollary; second send on the sender's own edge had it execute the closing
actions.)

**Upstream fix worth proposing:** an *auto-stamped* in_reply_to shouldn't outrank an explicit
pin — only an agent-passed one should.

Relates to
[feedback_a_fixer_session_cannot_message_a_sibling_fixer_session](feedback_a_fixer_session_cannot_message_a_sibling_fixer_session.md)
(why Main has to relay at all),
[feedback_thread_id_filter_for_session_existence](feedback_thread_id_filter_for_session_existence.md),
and [[slang/14664-require-enum-cases-feature.md]] (chain record).
