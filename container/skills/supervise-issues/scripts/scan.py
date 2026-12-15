#!/usr/bin/env python3
"""supervise-issues deterministic scan core.

The /supervise-issues skill (SKILL.md) is judgment-heavy prose, but a handful of
its rules are *pure computation* that the LLM kept getting wrong tick-to-tick —
each one has a documented production failure (#11613 silent 2 days, #11594 dark
for days, ~16 chains dropped 2026-06-05). Those are exactly the parts that
belong in tested code, not re-derived in-context every 6 hours:

  * NEW-chain discovery   = {live gh-issue threads} - {journaled keys} - {_archived keys}
  * last_activity_by_us   = max(our outbound / our commit-push / our bot comment)
  * direction-of-the-ball = latest actor bot vs non-bot, any bot reply after?
  * state classification   = awaiting_us / awaiting_human / silent / pr_open / ...
  * PR<->issue resolution   = trust the PR body's `Fixes #N`, not the thread_id

This script is PURE: it reads ONE JSON blob on stdin (the agent fetches all the
live data via `ncl` + `gh` and assembles it — see SKILL.md §1), classifies every
chain deterministically, and writes the result + the next supervisor-state.json
to stdout. No network, no subprocess, no clock surprises (an `--now` override is
accepted for tests). The LLM keeps every *judgment* call (nudge wording,
substantive-comment decisions, escalation) — it just acts on a trusted table
instead of recomputing the set math and the activity clock by hand.

INPUT (stdin), a JSON object:
{
  "now": "2026-06-26T10:00:00Z",            # optional; defaults to --now or error
  "bot_logins": ["nv-slang-bot[bot]", "nv-slang-bot"],   # optional, sensible default
  "state": { ...prior supervisor-state.json... },        # last tick; {} on first run
  "sessions": [                              # ncl sessions list --json -> .data
     {"id","thread_id","container_status","last_active","agent_group_id","group_folder"?,
      "group_paused"?,                       # the agent group's `paused` flag (ncl groups list)
      "cost_status"?}                        # 'stopped'|'ok' (or 'warn'|'escalated')|'unknown';
                                              # stamped by pull-universe.sh from one `ncl
                                              # cost-cap stopped` call. Absent/'unknown' means
                                              # no signal — NOT treated as cost_stopped.
  ],
  "chains": {                                # per gh-issue-<owner>/<repo>-<num> thread, what the agent fetched
     "gh-issue-shader-slang/slang-11487": {
        "repo": "shader-slang/slang", "issue": 11487,
        "sessions": ["sess-..."],                         # session ids on this thread
        "our_last_outbound": "2026-06-20T..Z"|null,       # newest outbound BY US on any of those sessions
        "last_outbound_text": "..."|null,                 # its text
        "last_outbound_session": "sess-..."|null,         # the session that wrote it
        "pr": {"number":1234,"state":"OPEN","isDraft":true,"fixes_issue":11487,"body_has_fixes":true}|null,
        "issue_open": true,
        "comments": [                                      # issue+PR comments/reviews, any order
           {"author":"andersjel","at":"2026-06-22T..Z","is_bot":false,"kind":"comment"},
           {"author":"nv-slang-bot[bot]","at":"2026-06-21T..Z","is_bot":true,"kind":"review"}
        ],
        "our_last_push": "2026-06-20T..Z"|null,           # newest commit/push on the PR branch BY US
        "pending_ask_user": false,                        # an open ask_user_question for this thread?
        "disposition": "active:human-debate"|...|null     # the tick's verdict (SKILL.md Step 3), optional
     }, ...
  }
}

`is_bot` per comment is authoritative when present; otherwise the author is
matched against bot_logins. Either identity (App `…[bot]` or user PAT) counts as
us — mirrors the host-side own-bot guard.

OUTPUT (stdout), a JSON object:
{
  "now": "...",
  "rows": [ {thread,repo,issue,pr,state,ball,delta,last_activity_by_us,
             needs_nudge,nudge_reason,action,non_nudge_reason,escalate,
             escalate_reason,github_artifact,disposition,disposition_expired,
             last_outbound_error_class,stopped_session_count,mis_threaded,
             needs_cost_notice,cost_notice_session,cost_notice_folder,
             cost_notice_link} ],
  # disposition_expired = the self-stop disposition text our later activity
  #   superseded this tick (see disposition_expired()); null otherwise. It is
  #   treated as absent and dropped from the next state's snapshot.
  # escalate_reason = why escalate is true ("" otherwise): silent ≥ 4h, or
  #   still stuck ≥ 24h after our newest nudgedAt (NO_PROGRESS_ESCALATE_S).
  # cost_notice_* are populated only on a cost_stopped row (the specific
  # blocked session id, its coworker folder, and the dashboard session-mode
  # deep-link "#/cw/<folder>/s/<session>"), empty strings otherwise.
  # action = 'nudge' iff needs_nudge else 'none' (strict 1:1; no 'suppress').
  # non_nudge_reason = enum-like token on 'none' rows (human-owned:<disp> |
  #   pr-open | running | fresh-dispatch | awaiting-human | cost-stopped |
  #   paused-group | terminal), else null.
  # state can be 'cost_stopped': a session on the chain hit its Tier-2 cost
  #   ceiling and is hard-blocked pending a human Continue/Stop decision (the
  #   dashboard's cost-approval card) — see any_session_cost_stopped. This
  #   ALWAYS has needs_nudge=False (nudging a blocked container does nothing;
  #   it cannot process another turn until a human acts). needs_cost_notice is
  #   the separate, mechanically-enforced trigger for the one-line factual
  #   GitHub comment: True only on the tick the chain enters (or changes
  #   within) cost_stopped, False on every subsequent unchanged tick — dedup
  #   reuses the same delta/lastState-transition tracking already computed for
  #   the board's 🆕/🔼/• tags, so it re-arms correctly across a
  #   resume-then-re-stop cycle with no extra bookkeeping.
  "postmortems": [ {thread,repo,issue,pr,superseded_by} ],   # open or closed chains a PR
  #   not ours superseded, with no postmortem.done yet (see superseded_by())
  "summary": {"in_flight","new","updated","same","awaiting_us","silent",
              "needs_nudge","must_nudge","escalate","closed","cost_stopped",
              "recent_failed_turns","first_recent_failure_at"},
  "state": { ...next supervisor-state.json (merged, snapshots refreshed)... }
}

Only OPEN issues appear in `rows` and the in-flight counts. A chain whose issue
is CLOSED (`issue_open:false`) is moved to `state._archived` (once) and dropped
from the live board — never classified or nudged. `summary.closed` reports how
many were archived this tick.

The script never decides *whether to send* a nudge — it sets needs_nudge + a
reason so the LLM composes and routes it (thread-keyed, per SKILL.md §3).
"""

import argparse
import json
import sys
from datetime import datetime, timezone

# Staleness windows (seconds) — mirror SKILL.md §2 thresholds.
FRESH_DISPATCH_S = 5 * 60
WORKING_S = 60 * 60
SILENT_S = 60 * 60
ESCALATE_S = 4 * 60 * 60
# A chain still needing a nudge this long after our newest nudgedAt escalates.
NO_PROGRESS_ESCALATE_S = 24 * 60 * 60

DEFAULT_BOT_LOGINS = ["nv-slang-bot[bot]", "nv-slang-bot"]
# The superseded-PR postmortem fires only for work superseded at or after this time, so
# chains superseded earlier never fire.
POSTMORTEM_SINCE = "2026-12-15T00:00:00Z"


def parse_ts(value):
    """ISO-8601 -> aware (UTC) datetime, or None.

    Inputs funnel here from two producers with different shapes: gh emits
    offset-aware ISO ("...Z"), while `ncl` emits a naive local-ISO ("2026-09-10
    00:00", no Z/offset). `datetime.fromisoformat` preserves that distinction,
    so a naive value would slip through and later blow up any max()/comparison
    against an aware one (the offset-naive vs offset-aware TypeError). Normalize
    at this single boundary — a bare naive value is treated as UTC — so every
    caller can rely on the "aware" contract the name promises.
    """
    if not value or not isinstance(value, str):
        return None
    try:
        ts = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return ts


def age_seconds(now, value):
    ts = parse_ts(value)
    if ts is None:
        return None
    return (now - ts).total_seconds()


def session_dispatch_ts(chain):
    """Earliest dispatch time for the chain, from the oldest session id.

    Session ids are minted `sess-<ms>-<rand>` at the moment the a2a dispatch
    creates the session, so the smallest embedded epoch-ms dates the chain's
    dispatch. It is already in scan's inputs (no extra query) and lets us age a
    chain that has produced ZERO activity-by-us — otherwise invisible to the
    silence clock, which is null until our first outbound/push/bot-comment.
    Returns an aware datetime, or None when no session id parses (non-standard
    ids / tests), in which case callers fall back to prior 'dispatched' behavior.
    """
    best = None
    for sid in chain.get("sessions", []):
        parts = str(sid).split("-")
        if len(parts) >= 3 and parts[0] == "sess" and parts[1].isdigit():
            ts = datetime.fromtimestamp(int(parts[1]) / 1000, tz=timezone.utc)
            if best is None or ts < best:
                best = ts
    return best


def is_bot_author(comment, bot_logins):
    """A comment is ours if it says so, else if its author is a known bot login."""
    if isinstance(comment.get("is_bot"), bool):
        return comment["is_bot"]
    return comment.get("author") in bot_logins


def latest(comments, predicate=lambda _: True):
    """Most recent comment (by `at`) matching predicate, or None."""
    best = None
    best_ts = None
    for c in comments:
        if not predicate(c):
            continue
        ts = parse_ts(c.get("at"))
        if ts is None:
            continue
        if best_ts is None or ts > best_ts:
            best, best_ts = c, ts
    return best


def compute_last_activity_by_us(chain, bot_logins):
    """max(our outbound, our push, our newest bot comment/review). ISO or None.

    SKILL.md §2 [MUST]: the silence clock is BY US — a human comment starts our
    responsiveness clock, it never resets it. So we deliberately ignore non-bot
    activity here.
    """
    candidates = []
    for key in ("our_last_outbound", "our_last_push"):
        ts = parse_ts(chain.get(key))
        if ts is not None:
            candidates.append(ts)
    bot_comment = latest(chain.get("comments", []), lambda c: is_bot_author(c, bot_logins))
    if bot_comment is not None:
        candidates.append(parse_ts(bot_comment.get("at")))
    candidates = [c for c in candidates if c is not None]
    if not candidates:
        return None
    return max(candidates).isoformat().replace("+00:00", "Z")


def compute_ball(chain, bot_logins):
    """Direction of the ball (SKILL.md §2 [MUST]).

    'ours'   -> latest actor is a non-bot AND no bot reply/comment after it.
    'human'  -> latest actor is the bot (we spoke last; waiting on a human), or
                a pending ask_user_question exists.
    'none'   -> no comments either way.
    """
    if chain.get("pending_ask_user"):
        return "human"
    comments = chain.get("comments", [])
    newest = latest(comments)
    if newest is None:
        return "none"
    if is_bot_author(newest, bot_logins):
        return "human"
    # Newest is a non-bot. Is there ANY bot activity strictly after it?
    newest_ts = parse_ts(newest.get("at"))
    newest_bot = latest(comments, lambda c: is_bot_author(c, bot_logins))
    # newest_ts can be None (the newest comment's `at` was missing/unparseable)
    # even though `newest` itself is non-None — guard it explicitly, else a
    # bot_ts-vs-None comparison below raises TypeError on malformed input.
    if newest_bot is not None and newest_ts is not None:
        bot_ts = parse_ts(newest_bot.get("at"))
        if bot_ts is not None and bot_ts >= newest_ts:
            return "human"
    return "ours"


def any_session_running(chain, sessions_by_id):
    for sid in chain.get("sessions", []):
        s = sessions_by_id.get(sid)
        if s and s.get("container_status") == "running":
            return True
    return False


def stopped_session_count(chain, sessions_by_id):
    """How many of this chain's sessions have a stopped container.

    A `stopped` container is one that exited — the sweep may respawn it on the
    next inbound, but right now nothing is running. `any_session_running` treats
    a stopped session identically to an absent one (it only branches on
    =='running'); this counts them so a stalled chain whose owning container
    died is visible for prioritization/explainability (NOT a nudge gate).
    """
    n = 0
    for sid in chain.get("sessions", []):
        s = sessions_by_id.get(sid)
        if s and s.get("container_status") == "stopped":
            n += 1
    return n


def any_stopped_errored(chain, sessions_by_id):
    """A session on this chain is stopped AND its last outbound classed as an error.

    Stopped-ness is derived from live session data (`container_status`, always
    present via `ncl sessions list`). `last_outbound_error_class` is set by
    pull-universe.sh from the newest outbound text (transient|unknown|permanent|
    None). Together they are the strongest "the handoff bounced" signal the
    supervisor can see — but it is additive prioritization only; the #12097
    nudge does NOT depend on it (scan already reached the right call for #12097
    via the silence clock — see we_owe_next_step).
    """
    return stopped_session_count(chain, sessions_by_id) > 0 and (
        chain.get("last_outbound_error_class") in ("transient", "unknown")
    )


def first_cost_stopped_session(chain, sessions_by_id):
    """The first cost-stopped session on this chain, as (session_id, group_folder).

    Deterministic order: walks `chain["sessions"]` in the exact order the agent
    listed them (the same single walk `any_session_cost_stopped` uses) and
    returns the FIRST session whose live `cost_status == "stopped"`. Returning
    the first — not "a" — match is what lets the row name one specific blocked
    session stably tick-to-tick, so the supervisor's factual GitHub notice
    (needs_cost_notice) can carry a concrete session-id + dashboard deep-link
    instead of re-deriving them. `group_folder` is "" when the session row
    didn't carry one (pull-universe.sh stamps it from `ncl groups list`;
    absent -> ""). Returns None when no session on the chain is cost-stopped.
    """
    for sid in chain.get("sessions", []):
        s = sessions_by_id.get(sid)
        if s and s.get("cost_status") == "stopped":
            return (sid, s.get("group_folder") or "")
    return None


def any_session_cost_stopped(chain, sessions_by_id):
    """A session on this chain hit its Tier-2 cost ceiling and is hard-blocked
    pending a human Continue/Stop decision (the dashboard's cost-approval card).

    `cost_status` is stamped per session by pull-universe.sh via `ncl cost-cap
    status` (container/agent-runner's persistCostCap() -> outbound.db
    session_state['cost_cap'].status). This is a POLICY/RUNTIME stop, not a
    liveness signal — orthogonal to `container_status` (which only tracks
    whether the container PROCESS exited) and to `last_outbound_error_class`
    (which infers a bounced handoff from outbound text). A cost-stopped
    container can easily still read container_status=='running': the runner
    ends the in-flight turn and refuses to spend further, it does not
    necessarily exit. So neither existing signal catches this case — a chain
    in this state will NOT self-recover from a nudge or from time passing; it
    is unstuck only by a human clicking Continue (or Stop) on the dashboard.

    Reimplemented in terms of first_cost_stopped_session so detection and the
    row's cost_notice_* naming fields share one deterministic walk.
    """
    return first_cost_stopped_session(chain, sessions_by_id) is not None


# Dispositions where a HUMAN (maintainer, external contributor, reporter) genuinely
# owns the next step, or the chain is terminal — bot-last there is a correct wait, not
# a stalled promise. Any other bot-last chain a fixer owns is ours to drive.
HUMAN_OWNED_DISPOSITION = (
    "human-debate", "external-pr", "maintainer-driving",
    "awaiting-pickup", "closed-by-us", "stood-down", "advisory",
)

# The subset of those tokens that record OUR OWN decision to stop (a NO-GO, a
# stand-down, a self-close) rather than a human actually driving. Such a park is a
# point-in-time call, so it expires once we act on the chain again — see
# disposition_expired. The remaining tokens (human-debate / external-pr /
# maintainer-driving / advisory) name a human owner and never expire.
SELF_STOP_DISPOSITION = ("stood-down", "closed-by-us", "awaiting-pickup")

# The notice the agent runner sends in place of an answer when a turn fails
# (container/agent-runner/src/formatter.ts), matched in lower case.
FAILED_TURN_NOTICE = "something went wrong and i couldn't answer"

# A failed turn this recent counts toward summary.recent_failed_turns, the
# fleet-outage signal the tick reports as one board line (SKILL.md).
RECENT_FAILURE_S = 3600

# The one disposition that ends a chain (reference.md: terminal -> _archived); a
# failed turn from before we closed it does not reopen it.
CLOSED_DISPOSITION = "closed-by-us"


def last_turn_failed(chain):
    """True iff our newest outbound on this chain is the runner's failed-turn notice.

    The notice is the runner's own text for a turn that ended on an error (a 429
    at model capacity, a provider outage), so unlike last_outbound_error_class,
    which also matches a normal reply that mentions "503", it never fires on work
    that succeeded. Consider a triager whose turn hit "Model capacity reached":
    the user got "Sorry, something went wrong and I couldn't answer", the issue
    got nothing, and the chain stays failed until a later turn of that session
    answers and replaces the notice as the newest outbound.
    """
    return FAILED_TURN_NOTICE in (chain.get("last_outbound_text") or "").lower()


def failed_turn_in_paused_group(chain, sessions_by_id):
    """True iff our last turn failed in a session whose agent group is paused.

    pull-universe.sh names the session that wrote the newest outbound
    (`last_outbound_session`) and stamps each session with its group's `paused`
    flag (`group_paused`). The host starts no container for a paused group, so a
    nudge cannot retry the turn; the retry waits on whoever unpauses the group.
    Consider an approver group its owner paused after one of its turns failed:
    the notice stays that chain's newest outbound for weeks, and once the group
    is unpaused this returns False and the failed turn is nudged as usual. A
    session without the stamp counts as not paused, so a missing signal still
    nudges.
    """
    session = sessions_by_id.get(chain.get("last_outbound_session")) or {}
    return last_turn_failed(chain) and session.get("group_paused") is True


def failed_turn_to_retry(chain, sessions_by_id):
    """True iff our last turn failed and a nudge can wake its session to retry it."""
    return last_turn_failed(chain) and not failed_turn_in_paused_group(chain, sessions_by_id)


def disposition_expired(chain, last_by_us):
    """True iff the chain's disposition is a self-stop park that our own later
    activity has superseded. The single source of truth: run() strips an expired
    disposition from the chain before classify / we_owe_next_step /
    compute_non_nudge_reason see it, and drops it from the next state.

    Expired iff: it carries a SELF_STOP token, carries none of the human-owner
    tokens, has a stamp (`disposition_at`, set by run() from the prior snapshot's
    `dispositionAt` only while the text is unchanged), and last_by_us is strictly
    later than that stamp. Root of #13073: a 09-14 "stood-down … NO-GO" was carried
    forward forever, so the chain stayed parked after the fixer resumed work
    (09-15→09-16) and through five silent days until the maintainer asked "What
    has happened to this PR?" (09-21). An unstamped (legacy) disposition is
    stamped on first sight, so it expires only after our NEXT activity."""
    disp = (chain.get("disposition") or "").lower()
    if not any(tok in disp for tok in SELF_STOP_DISPOSITION):
        return False
    if any(tok in disp for tok in HUMAN_OWNED_DISPOSITION if tok not in SELF_STOP_DISPOSITION):
        return False
    stamp = parse_ts(chain.get("disposition_at"))
    ours = parse_ts(last_by_us)
    return stamp is not None and ours is not None and ours > stamp


def has_live_pr(chain):
    """A PR is the chain's artifact only while OPEN or MERGED. A CLOSED-unmerged PR
    is an abandoned attempt, not a deliverable — #13073's closed #13112 read as
    "artifact exists" and hid the fixer's owed next step."""
    return str((chain.get("pr") or {}).get("state") or "").upper() in ("OPEN", "MERGED")


# EXACT agent-group folders whose coworker renders its verdict as an approval-ledger
# decision — NEVER a GitHub comment. `slang-pr-approver` / `slangpy-pr-approver` are
# shadow reviewers: they read a PR and write a decision row, they do not post. So on
# a chain held ONLY by such a role "a human/bot-reviewer commented last, unanswered
# by us" (ball=='ours') is ALWAYS true — a STRUCTURAL artifact, not a stalled turn.
# An EXACT allowlist, NOT a substring test: a hypothetical writable role like
# "slang-pr-approver-fixer" or "slang-pr-disapprover" must NOT be mistaken for it.
READ_ONLY_ROLE_FOLDERS = frozenset({"slang-pr-approver", "slangpy-pr-approver"})


def is_read_only_role_only(chain, sessions_by_id):
    """True iff the chain references ≥1 session AND *every* referenced session is a
    positively-identified read-only role (an exact READ_ONLY_ROLE_FOLDERS match).

    FAILS CLOSED: if ANY referenced session is missing from sessions_by_id, or has an
    empty/unrecognized `group_folder`, we cannot prove the chain is read-only-only,
    so we return False and it keeps its normal (possibly nudged) classification. That
    is what keeps a genuine fixer/triager on the chain — even one whose session row
    is absent or unstamped (`group_folder` is optional in the input) — from being
    silently parked. Measured 2026-09-11: of 95 awaiting_us chains only 21 are
    approver-only; this suppresses exactly those (#12389/#12836/#12968) and leaves
    the other 74 fixer/triager-owned awaiting_us chains nudging as before.
    """
    sids = chain.get("sessions", [])
    if not sids:
        return False
    saw_read_only = False
    for sid in sids:
        folder = ((sessions_by_id.get(sid) or {}).get("group_folder") or "").lower()
        if folder in READ_ONLY_ROLE_FOLDERS:
            saw_read_only = True
        else:
            return False  # missing / empty / unknown / writable -> not read-only-only
    return saw_read_only


def recorded_marker_ts(value):
    """Parse an LLM-recorded action marker (`nudgedAt` / `escalatedAt`) to the newest
    valid datetime it represents, or None.

    Accepts an ISO-8601 string, or a non-empty list of them (older ticks stored a
    history list). Returns None for None / "" / [] / malformed input — so the
    cooldown never accepts an empty or garbage marker as proof that we already acted
    (which would silence a chain that was, in fact, never nudged)."""
    if isinstance(value, list):
        times = [parse_ts(v) for v in value]
        times = [t for t in times if t is not None]
        return max(times) if times else None
    return parse_ts(value)


def acted_and_quiet(marker_ts, newest_material_ts):
    """True iff we recorded an action (marker_ts) AND no externally-material event has
    happened since — i.e. the newest external event on the chain is not newer than the
    marker.

    `newest_material_ts` is the max observation time of the events a human could be
    waiting on: a fresh non-bot comment/review, a coarse PR-state transition, a
    cost-cap episode, or a failed turn of ours after the marker (see run()). It is
    a DURABLE, level comparison against the marker
    — not an edge comparison to the previous tick — so a re-arm survives ticks on
    which the LLM took no action (the round-3 permanent-suppression bug). It
    deliberately excludes the classified `state` and last_activity_by_us: both are
    functions of our own clock (a nudge advances our_last_outbound, and `state` is
    derived from silent_age), so keying re-arm on either lets a sent nudge re-trigger
    itself with no external change — the self-rearm bug. None of the material events
    is advanced by a nudge that lands, so a marker set after them stays quiet."""
    if marker_ts is None:
        return False
    return newest_material_ts is None or newest_material_ts <= marker_ts


def we_owe_next_step(chain, sessions_by_id, silent_age):
    """Bot-last, but WE own the next step (root cause of slang#12002).

    The direction-of-the-ball heuristic (compute_ball) reads bot-last as
    'awaiting_human', but bot-last is ambiguous: it is either a genuine handoff to
    a human OR a promise we still owe ("Will update here when the PR is up"). This
    disambiguates deterministically: a fixer-role session is on the thread, no live
    PR / owed artifact exists yet, no human-owned disposition says otherwise, and
    we've been silent past the soft-nudge window. Such a chain is ours to wake, not park.
    """
    disp = (chain.get("disposition") or "").lower()
    if any(tok in disp for tok in HUMAN_OWNED_DISPOSITION):
        return False  # a human genuinely owns it -> leave alone
    if has_live_pr(chain):
        return False  # live PR -> artifact present; Step 2b/CI owns the nudge
    has_fixer = any(
        "fixer" in (sessions_by_id.get(sid, {}).get("group_folder") or "")
        for sid in chain.get("sessions", [])
    )
    if not has_fixer:
        return False  # triage-only chain -> bot-last legitimately awaits a human
    # Additive limb (does NOT weaken the existing condition): a fixer-owned chain
    # whose owning container is stopped with an error-class last outbound has
    # BOUNCED — it will not self-recover on its own, so it is ours to wake even if
    # the silence clock is still fresh. This is the #12097 shape (transient auth
    # bounce). Belt-and-suspenders with the host a2a-redrive; the supervisor is
    # the fallback for handoffs that surface as issue chains.
    if any_stopped_errored(chain, sessions_by_id):
        return True
    return silent_age is not None and silent_age >= SILENT_S


def compute_non_nudge_reason(chain, sessions_by_id, ball, state, needs_nudge):
    """Deterministic, enum-like reason a NON-nudge row is not being nudged.

    Only meaningful when needs_nudge is False (a nudge row's `action` is always
    'nudge' and carries no non_nudge_reason). The value is a closed token set —
    NOT free prose — so the board is auditable and the LLM cannot recreate the
    same "narrate-it-away" ambiguity that stranded #12097 in a prose field.

    Tokens:
      cost-stopped        a session hit its cost ceiling; awaiting human decision
      paused-group        our last turn failed in a paused agent group; its
                          unpause re-arms the failed-turn nudge
      human-owned:<disp>  human-owned disposition genuinely owns the next step
      read-only-role      chain held only by a read-only role (approver); verdict
                          is a ledger decision, not a GitHub post — nothing to nudge
      pr-open             a live (OPEN/MERGED) PR exists; CI/Step-2b owns the nudge
      running             a live container acted within the working window
      awaiting-human      we spoke last, no fixer-owed promise outstanding
      fresh-dispatch      dispatched/working; inside the fresh/working window
      terminal            not in-flight (closed/archived)
    """
    if needs_nudge:
        return None
    if state == "cost_stopped":
        return "cost-stopped"
    disp = (chain.get("disposition") or "").lower()
    # Same order as classify(): closed-by-us holds a failed turn, paused or not.
    if CLOSED_DISPOSITION not in disp and failed_turn_in_paused_group(chain, sessions_by_id):
        return "paused-group"
    for tok in HUMAN_OWNED_DISPOSITION:
        if tok in disp:
            return f"human-owned:{tok}"
    if is_read_only_role_only(chain, sessions_by_id):
        return "read-only-role"
    if has_live_pr(chain):
        return "pr-open"
    if state in ("fixing", "pr_open") and any_session_running(chain, sessions_by_id):
        return "running"
    if state in ("dispatched", "working"):
        return "fresh-dispatch"
    if ball == "human":
        return "awaiting-human"
    return "terminal"


def classify(now, chain, sessions_by_id, bot_logins):
    """Return (state, ball, last_activity_by_us, needs_nudge, nudge_reason)."""
    ball = compute_ball(chain, bot_logins)
    last_by_us = compute_last_activity_by_us(chain, bot_logins)
    silent_age = age_seconds(now, last_by_us)  # None if we've never acted
    running = any_session_running(chain, sessions_by_id)
    pr = chain.get("pr")

    # cost_stopped — a session on this chain hit its Tier-2 cost ceiling and is
    # hard-blocked pending a human Continue/Stop decision. This MUST run before
    # all three ball branches below (including 'ours'): no nudge can un-stick
    # this regardless of who spoke last on GitHub — the container will not
    # process another turn until a human acts on the dashboard. Left to fall
    # through, a long-silent cost-stopped chain would eventually hit the
    # ordinary silence-clock nudge paths (we_owe_next_step's SILENT_S fallback
    # on the 'human' branch, or the silence-clock checks on the 'none' branch)
    # exactly like a genuinely stuck chain — which is the bug this guards
    # against. `escalate` (computed by the caller) is gated on state=='silent',
    # so it is naturally False here too — a cost stop is not something the
    # supervisor escalates via ask_user_question; the dashboard card already
    # carries that decision to the human.
    if any_session_cost_stopped(chain, sessions_by_id):
        return ("cost_stopped", ball, last_by_us, False, "")

    # human-owned park — a prior tick recorded a disposition whose token says a
    # human (maintainer/contributor) owns the next step ("maintainer-driving /
    # human-debate / stood-down / awaiting-pickup / external-pr / advisory /
    # closed-by-us"). Such a chain is deliberately parked: it is NOT ours to nudge
    # no matter who spoke last or how long it's been quiet. we_owe_next_step
    # already honors these exact tokens on the bot-last branch (slang#12002); this
    # top-level check is the single source of truth so ALL three ball directions
    # treat a human-owned park identically — previously ball=='ours' (human spoke
    # last) and ball=='none' (silence clock) skipped the check and re-flagged
    # months-old parked chains (measured 2026-09-10: e.g. slang-6970 parked
    # "advisory:maintainer-driving — no action" since June, and slang-11612
    # "advisory:maintainer-driving" idle 7wk, both wrongly nudged). A chain with
    # NO disposition, or an active-work disposition ("fixing"/"in_progress"),
    # falls through unchanged and is still classified by ball/silence below — as
    # does a self-stop disposition our later activity expired (run() strips it
    # first; see disposition_expired).
    disp = (chain.get("disposition") or "").lower()

    # failed turn — our newest outbound is the runner's failed-turn notice, so the
    # last thing a session of ours tried did not happen. That is ours to retry
    # whatever a prior tick recorded: a park written because of the failure
    # ("advisory:operator-decision — provider failure") would otherwise hold the
    # chain until a human acts, and the nudge itself is the capacity probe.
    # Checked before the human-owned park for that reason; closed-by-us still wins
    # (a later failed turn has already expired it in run()). The run() cooldown
    # re-arms the nudge when the nudged turn fails again, at most once per gate run.
    # A failed turn in a paused group is not retried: the chain is classified by
    # the rules below until the group is unpaused.
    if failed_turn_to_retry(chain, sessions_by_id) and CLOSED_DISPOSITION not in disp:
        return ("awaiting_us", ball, last_by_us, True,
                "our last turn failed (couldn't answer); wake the session to retry")

    if any(tok in disp for tok in HUMAN_OWNED_DISPOSITION):
        return ("awaiting_human", ball, last_by_us, False, "")

    # read-only-role park — a chain held EXCLUSIVELY by a read-only role
    # (slang-pr-approver / slangpy-pr-approver) records its verdict in the approval
    # ledger, never as a GitHub comment. So ball=='ours' ("a human/CodeRabbit-style
    # reviewer commented last, unanswered by us") is a STRUCTURAL artifact, not a
    # stalled turn — the role already acted and a nudge cannot make it post a reply
    # it never emits. Park it as awaiting_human: the human now owns merge/close on
    # the recorded decision. Same "single source of truth before the ball branches"
    # placement as the human-owned park above, so ball=='none' (an approver chain
    # with no comments yet) is covered too. Strictly guarded to read-only-ONLY
    # chains (is_read_only_role_only): a fixer/triager also on the chain still owes
    # a GitHub reply and keeps its awaiting_us nudge. Root of ~21 of the 95
    # awaiting_us false-positives that inflated must_nudge and drove the supervisor
    # report-only (measured 2026-09-11; #12389/#12836/#12968 are the canonical shape).
    if is_read_only_role_only(chain, sessions_by_id):
        return ("awaiting_human", ball, last_by_us, False, "")

    # awaiting_us — ball is in our court, our session is not actively closing it.
    # STUCK regardless of how recent the human comment is (SKILL.md §2 [MUST]).
    if ball == "ours":
        # A running session that has acted within the working window is allowed
        # to be mid-response; otherwise it's on us and needs a wake.
        if running and silent_age is not None and silent_age < WORKING_S:
            return ("fixing" if pr is None else "pr_open", ball, last_by_us, False, "")
        return ("awaiting_us", ball, last_by_us, True, "human spoke last, unanswered by us; wake owning tier")

    # awaiting_human — we spoke last / a question is pending. Leave alone UNLESS a
    # fixer owns an artifact-less chain that has gone dark: bot-last there is a
    # promise we still owe, not a handoff (root cause of slang#12002).
    if ball == "human":
        if we_owe_next_step(chain, sessions_by_id, silent_age):
            return ("awaiting_us", ball, last_by_us, True,
                    "fixer owns this chain, no PR, silent ≥ threshold; wake the fixer")
        return ("awaiting_human", ball, last_by_us, False, "")

    # ball == 'none' — no GitHub conversation yet; fall back to the silence clock.
    if silent_age is None:
        # We have produced NO activity-by-us (no outbound, no push, no bot
        # comment). A brand-new dispatch is legitimately quiet — but a chain that
        # has held a session for a long time with zero activity AND no resumable
        # artifact has stalled at the handoff: its triage/fix turn bounced before
        # writing anything, so the silence clock stays null and the chain hid as
        # 'fresh' forever. Root cause of slang#12165 — the triager turn bounced
        # (bounced-transient, zero outbound, no issue comment) yet the retry
        # container read as "triager RUNNING — fresh, not stuck" tick after tick.
        # Age against the dispatch time (oldest session id's ms) instead. Liveness
        # is NOT progress: a 'running' container whose message bounced is still
        # stuck, so we deliberately do NOT let any_session_running suppress this.
        if github_artifact(chain):
            # Something landable exists; the PR / CI / §2b paths own its nudge.
            return ("dispatched", ball, last_by_us, False, "")
        dts = session_dispatch_ts(chain)
        dispatch_age = (now - dts).total_seconds() if dts is not None else None
        if dispatch_age is None or dispatch_age < WORKING_S:
            return ("dispatched", ball, last_by_us, False, "")
        if dispatch_age < ESCALATE_S:
            return ("silent", ball, last_by_us, True,
                    ("dispatched ≥ working window, zero activity/artifact by us "
                     "— handoff likely bounced; wake owning tier"))
        return ("silent", ball, last_by_us, True,
                ("dispatched ≥ 4h, zero activity/artifact by us — handoff "
                 "bounced; escalate to operator"))
    if silent_age < FRESH_DISPATCH_S:
        return ("dispatched", ball, last_by_us, False, "")
    if silent_age < WORKING_S:
        return ("pr_open" if pr else "working", ball, last_by_us, False, "")
    if silent_age < ESCALATE_S:
        return ("silent", ball, last_by_us, True, "no activity by us ≥ 60 min; soft nudge")
    return ("silent", ball, last_by_us, True, "no activity by us ≥ 4h; escalate to operator")


def github_artifact(chain):
    pr = chain.get("pr")
    if pr and pr.get("number"):
        repo = chain.get("repo", "")
        return f"https://github.com/{repo}/pull/{pr['number']}"
    # No-PR chain: the agent supplies the triage/review comment URL (§1a).
    return chain.get("github_artifact_url")


def mis_threaded(chain):
    """The thread_id names issue N; the PR body says it fixes M != N (reused session).

    `chain["issue"]` is already N (pull-universe.sh parses it out of the
    thread_id once when building the chain universe — see THREADS in that
    script), so this doesn't need the thread_id string itself.
    """
    pr = chain.get("pr")
    if not pr:
        return False
    fixes = pr.get("fixes_issue")
    return fixes is not None and fixes != chain.get("issue")


def snapshot(state, key):
    """The dict stored under `key` in a supervisor state, or {} when it is absent or not a
    dict. The state also holds free-form entries, such as a string note under a key
    `gh-issue-<owner>/<repo>-<num>_note`."""
    value = state.get(key) if isinstance(state, dict) else None
    return value if isinstance(value, dict) else {}


def superseded_by(chain):
    """The number of the PR that superseded our work on the chain, or None.

    Our work is superseded when a PR that is not ours closes the issue (merged), or names it
    while our PR closed unmerged (open or merged), at or after POSTMORTEM_SINCE. Consider an
    issue where our PR on fix/issue-7 closes unmerged and a maintainer's PR "Fixes #7"
    merges: that maintainer PR is returned. Our own merged PR is never superseded.
    `linked_prs` comes from pull-universe.sh, fresh each pull."""
    prs = [p for p in chain.get("linked_prs") or [] if isinstance(p, dict)]
    if any(p.get("ours") and p.get("state") == "MERGED" for p in prs):
        return None
    if chain.get("issue_open") is False:
        theirs = [p for p in prs if not p.get("ours") and p.get("closes") and p.get("state") == "MERGED"]
        when = parse_ts(chain.get("issue_closed_at"))
    else:
        theirs = [p for p in prs if not p.get("ours") and p.get("closes")
                  and p.get("state") in ("OPEN", "MERGED")]
        closed = [t for p in prs if p.get("ours") and p.get("state") == "CLOSED"
                  and (t := parse_ts(p.get("closedAt"))) is not None]
        when = max(closed, default=None)
    if not theirs or when is None or when < parse_ts(POSTMORTEM_SINCE):
        return None
    return min(theirs, key=lambda p: (p.get("state") != "MERGED", -int(p.get("number") or 0)))["number"]


def run(payload):
    now = parse_ts(payload.get("now"))
    if now is None:
        raise SystemExit("scan.py: input missing a valid 'now' (ISO-8601 with Z)")
    bot_logins = payload.get("bot_logins") or DEFAULT_BOT_LOGINS
    prior_state = payload.get("state") or {}
    sessions = payload.get("sessions") or []
    chains = payload.get("chains") or {}

    sessions_by_id = {s["id"]: s for s in sessions if s.get("id")}

    # --- NEW-chain discovery: set math on KEYS only (SKILL.md §1 [MUST]). ---
    # Live universe = every gh-issue thread the agent passed in `chains`
    # (the agent built it from `ncl sessions list` filtered client-side, since
    # `--thread-prefix` is silently ignored by ncl — see SKILL.md note).
    live_keys = set(chains.keys())
    archived = prior_state.get("_archived", {}) if isinstance(prior_state, dict) else {}
    journaled_keys = {k for k in prior_state if k.startswith("gh-issue-") and snapshot(prior_state, k)}
    archived_keys = {k for k in archived if k.startswith("gh-issue-")}
    new_keys = live_keys - journaled_keys - archived_keys

    rows = []
    # Chains, open or closed, whose work a PR that is not ours superseded and that have no
    # recorded postmortem yet (SKILL.md Step 7).
    postmortems = []
    next_state = dict(prior_state)  # shallow copy; we refresh per-chain snapshots
    counts = {
        "in_flight": 0, "new": 0, "updated": 0, "same": 0,
        "awaiting_us": 0, "silent": 0, "needs_nudge": 0, "escalate": 0,
        "closed": 0,
        # must_nudge = number of action='nudge' rows this tick. The §3
        # fails-loudly check compares the nudges the LLM actually sent against
        # this count; a mismatch is a SUPERVISOR INVARIANT VIOLATION. It equals
        # needs_nudge by construction (action is 1:1 with needs_nudge) but is
        # emitted separately as the explicit reconciliation target.
        "must_nudge": 0,
        # cost_stopped = chains currently in the cost_stopped state this tick
        # (regardless of whether needs_cost_notice fired — see that field).
        "cost_stopped": 0,
        # nudge_cooldown = chains that classify()'d as needs_nudge this tick but
        # were parked because we already nudged them and nothing changed since
        # (see the action-cooldown block below). Surfaced so the board can show
        # "already-nudged, unchanged" chains distinctly from never-actionable ones.
        "nudge_cooldown": 0,
        # recent_failed_turns = chains whose newest outbound is the failed-turn
        # notice and is under RECENT_FAILURE_S old; first_recent_failure_at is
        # the oldest of those. Many at once means one cause (a model or
        # provider outage), not many stuck chains.
        "recent_failed_turns": 0,
        "first_recent_failure_at": None,
    }

    for thread in sorted(live_keys):
        chain = chains[thread]
        theirs = superseded_by(chain)
        if theirs is not None and not (snapshot(snapshot(prior_state, thread), "postmortem").get("done")
                                       or snapshot(snapshot(archived, thread), "postmortem").get("done")):
            postmortems.append({"thread": thread, "repo": chain.get("repo"), "issue": chain.get("issue"),
                                "pr": (chain.get("pr") or {}).get("number"), "superseded_by": theirs})

        # We only supervise OPEN issues. A chain whose issue is CLOSED
        # (pull-universe emits it as a minimal stub with issue_open:false) is
        # done — never classify, nudge, or count it as in-flight. Move it to
        # _archived once and drop it from the live board. Without this guard the
        # closed stub (empty comments) classifies as 'dispatched'/'silent' and
        # keeps consuming a board row and, worse, could draw a nudge — work on a
        # chain no human is waiting on.
        if chain.get("issue_open") is False:
            archived_map = next_state.get("_archived")
            if not isinstance(archived_map, dict):
                archived_map = dict(archived) if isinstance(archived, dict) else {}
            prior_snap = snapshot(prior_state, thread)
            if not isinstance(archived_map.get(thread), dict):
                archived_map[thread] = {
                    "issue": chain.get("issue"),
                    "repo": chain.get("repo"),
                    "reason": "issue closed",
                    "archivedAt": now.isoformat().replace("+00:00", "Z"),
                    "githubArtifactUrl": prior_snap.get("githubArtifactUrl"),
                }
            # A postmortem recorded on the chain's entry stays with the archived chain.
            if prior_snap.get("postmortem"):
                archived_map[thread]["postmortem"] = prior_snap["postmortem"]
            next_state["_archived"] = archived_map
            next_state.pop(thread, None)  # drop the live top-level snapshot
            counts["closed"] += 1
            continue

        prior = snapshot(prior_state, thread)

        # Disposition stamp: carry the prior `dispositionAt` in only while the text
        # is unchanged; a new/changed/legacy disposition is stamped at this tick
        # (snapshot refresh below). An expired self-stop park is stripped from the
        # chain here, once, so every downstream check sees it as absent.
        chain = dict(chain)
        same_disp = bool(chain.get("disposition")) and prior.get("disposition") == chain["disposition"]
        chain["disposition_at"] = prior.get("dispositionAt") if same_disp else None
        expired_disp = None
        if disposition_expired(chain, compute_last_activity_by_us(chain, bot_logins)):
            expired_disp = chain.pop("disposition")

        state, ball, last_by_us, needs_nudge, reason = classify(
            now, chain, sessions_by_id, bot_logins
        )

        is_new = thread in new_keys
        # Delta vs last tick: state change or fresher activity than the snapshot.
        changed = (
            prior.get("lastState") != state
            or prior.get("lastActivityAt") != last_by_us
            or prior.get("lastPrState") != (chain.get("pr") or {}).get("state")
        )
        if is_new:
            delta = "new"
        elif changed:
            delta = "updated"
        else:
            delta = "same"

        # needs_cost_notice — the mechanically-enforced trigger for the ONE-LINE
        # factual GitHub comment (never a nudge). True only when the chain is
        # cost_stopped AND something changed since last tick (delta != 'same') —
        # i.e. the FIRST tick of a given stop episode, or a resume that flips
        # back to cost_stopped later (which necessarily passes through a
        # different lastState in between, so delta is 'updated' again on
        # re-stop). A chain that stays cost_stopped tick-to-tick with nothing
        # else changed has delta=='same' here, so this stays False — no repeat
        # comment. Reuses `delta`'s existing lastState-transition tracking
        # rather than inventing a second dedup mechanism (same spirit as R4).
        needs_cost_notice = state == "cost_stopped" and delta != "same"

        # cost_notice_* — ready-made fields for the supervisor's factual GitHub
        # notice on a cost_stopped chain: the SPECIFIC blocked session id, its
        # coworker folder, and a dashboard session-mode deep-link
        # (#/cw/<folder>/s/<session>; NO domain — a relative hash route, kept
        # domain-less on purpose so the internal dashboard host never leaks into
        # the PUBLIC shader-slang issue/PR comment). Empty strings on any
        # non-cost_stopped row (not applicable), so every row carries the keys.
        cost_notice_session = ""
        cost_notice_folder = ""
        cost_notice_link = ""
        if state == "cost_stopped":
            stopped = first_cost_stopped_session(chain, sessions_by_id)
            if stopped is not None:
                cost_notice_session, cost_notice_folder = stopped
                cost_notice_link = f"#/cw/{cost_notice_folder}/s/{cost_notice_session}"

        # Effective age escalates on the dispatch clock when we never acted
        # (last_by_us is None) — else a bounced-at-dispatch chain would nudge but
        # never escalate, since age_seconds(None) is None -> 0.
        eff_age = age_seconds(now, last_by_us)
        if eff_age is None:
            dts = session_dispatch_ts(chain)
            eff_age = (now - dts).total_seconds() if dts is not None else None
        escalate = state == "silent" and (eff_age or 0) >= ESCALATE_S
        escalate_reason = "no activity by us ≥ 4h" if escalate else ""

        # --- action cooldown (SKILL.md §3: do NOT re-fire the same action on a chain
        # we already acted on when nothing a human is waiting on has changed since).
        # Root cause of the report-only drift: scan re-emitted needs_nudge for the
        # same long-parked chains every 12h — measured 2026-09-11 must_nudge≈122 vs
        # ~5 actually sent — because the flag never cleared once raised, so real fresh
        # chains drowned in the noise. `nudgedAt` / `escalatedAt` are the authoritative
        # "already acted" markers the LLM records when it actually sends (SKILL §3);
        # `snap = dict(prior)` below carries them forward untouched.
        #
        # We suppress only while the newest EXTERNAL, human-observable event on the
        # chain is not newer than the marker. Four such events, each recorded with a
        # DURABLE observation timestamp (carried forward in the snapshot, so a re-arm
        # survives ticks the LLM skipped — the round-3 permanent-suppression fix):
        #   * a fresh non-bot comment/review        (newest_inbound_ts, from the payload)
        #   * a coarse PR-state transition           (pr_state_changed_at)
        #   * a cost-cap episode (stop/resume)       (cost_stopped_at)
        #   * a failed turn after our nudge          (failed_turn_at, see below)
        # None is advanced by our own nudge (unlike last_activity_by_us / the
        # silent_age-derived `state`), so a sent nudge cannot re-arm itself. A genuine
        # ball-flip arrives WITH a new comment, so it re-arms via newest_inbound. A
        # never-acted chain (no valid marker) is untouched — its first action fires.
        now_iso = now.isoformat().replace("+00:00", "Z")
        newest_inbound = latest(
            chain.get("comments", []), lambda c: not is_bot_author(c, bot_logins)
        )
        newest_inbound_ts = parse_ts(newest_inbound.get("at")) if newest_inbound else None

        pr_state = (chain.get("pr") or {}).get("state")
        # Record the PR-transition time on the tick we first OBSERVE a change (skip a
        # brand-new chain's first sighting), then carry it forward. Durable: it keeps
        # re-arming until a later marker post-dates it.
        pr_state_changed_at = prior.get("prStateChangedAt")
        if thread not in new_keys and prior.get("lastPrState") != pr_state:
            pr_state_changed_at = now_iso
        # Record/refresh the cost-episode time every tick the chain is cost_stopped; a
        # later resume-then-stall then post-dates the old marker and re-arms.
        cost_stopped_at = prior.get("costStoppedAt")
        if state == "cost_stopped":
            cost_stopped_at = now_iso

        # A failed turn newer than our nudge means the nudge did not land (the woken
        # turn failed too), so it re-arms like an external event. A nudge that lands
        # produces a normal outbound, never the notice, so this cannot self-rearm.
        failed_turn_at = (parse_ts(chain.get("our_last_outbound"))
                          if failed_turn_to_retry(chain, sessions_by_id) else None)

        newest_material_ts = max(
            (t for t in (newest_inbound_ts, parse_ts(pr_state_changed_at),
                         parse_ts(cost_stopped_at), failed_turn_at) if t is not None),
            default=None,
        )

        nudged_at = recorded_marker_ts(prior.get("nudgedAt"))
        nudge_cooldown = needs_nudge and acted_and_quiet(nudged_at, newest_material_ts)
        if nudge_cooldown:
            needs_nudge = False
            reason = ""
            # Nudge without progress escalates: still stuck (classify wanted a nudge)
            # ≥ NO_PROGRESS_ESCALATE_S after our newest nudge, with nothing external
            # since. Replaces the prose-only "nudged twice → escalate" — the cooldown
            # never re-nudges a quiet chain, so it could never be nudged twice
            # (#13073 sat 5 days after a nudge). The escalatedAt gate below fires it
            # once per episode.
            nudge_age = (now - nudged_at).total_seconds() if nudged_at is not None else 0
            if nudge_age >= NO_PROGRESS_ESCALATE_S:
                escalate = True
                escalate_reason = (f"nudged {int(nudge_age // 3600)}h ago, still stuck, "
                                   "nothing external since; escalate to operator")
        if escalate and acted_and_quiet(
            recorded_marker_ts(prior.get("escalatedAt")), newest_material_ts,
        ):
            escalate = False
            escalate_reason = ""

        # Action plan — the mechanical enforcement surface (SKILL.md §3).
        # `action` is a strict 1:1 function of `needs_nudge`: True -> 'nudge',
        # False -> 'none'. There is DELIBERATELY no 'suppress' action — a nudge
        # row can never be turned off downstream. The human-owned case does not
        # need one: we_owe_next_step already returns False for it, so it never
        # reaches needs_nudge=True and surfaces here as action='none' with a
        # 'human-owned:<disp>' non_nudge_reason. This closes the prose-override
        # hole that stranded #12097 (PR #901's wording alone was insufficient).
        action = "nudge" if needs_nudge else "none"
        non_nudge_reason = (
            "nudge-cooldown" if nudge_cooldown
            else compute_non_nudge_reason(chain, sessions_by_id, ball, state, needs_nudge)
        )

        rows.append({
            "thread": thread,
            "repo": chain.get("repo"),
            "issue": chain.get("issue"),
            "pr": (chain.get("pr") or {}).get("number"),
            "state": state,
            "ball": ball,
            "delta": delta,
            "last_activity_by_us": last_by_us,
            "needs_nudge": needs_nudge,
            "nudge_reason": reason,
            "action": action,
            "non_nudge_reason": non_nudge_reason,
            "escalate": escalate,
            "escalate_reason": escalate_reason,
            "github_artifact": github_artifact(chain),
            "disposition": None if expired_disp else (chain.get("disposition") or prior.get("disposition")),
            "disposition_expired": expired_disp,
            "last_outbound_error_class": chain.get("last_outbound_error_class"),
            "stopped_session_count": stopped_session_count(chain, sessions_by_id),
            "mis_threaded": mis_threaded(chain),
            "needs_cost_notice": needs_cost_notice,
            "cost_notice_session": cost_notice_session,
            "cost_notice_folder": cost_notice_folder,
            "cost_notice_link": cost_notice_link,
        })

        # Refresh the durable snapshot — preserve prior bookkeeping fields
        # (nudgedAt, postmortem, etc.) the LLM/other steps maintain.
        snap = dict(prior)
        # lastState only feeds the next delta. A tick's verdict reaches scan.py as
        # `disposition`; lastState is never read as one, so it is always overwritten.
        snap["lastState"] = state
        snap["lastActivityAt"] = last_by_us
        snap["lastPrState"] = (chain.get("pr") or {}).get("state")
        snap["lastObservedActivity"] = now_iso
        # Durable external-event clocks for the action cooldown (carried forward so a
        # re-arm survives ticks the LLM skipped). Only stored once observed.
        if pr_state_changed_at is not None:
            snap["prStateChangedAt"] = pr_state_changed_at
        if cost_stopped_at is not None:
            snap["costStoppedAt"] = cost_stopped_at
        if expired_disp is not None:
            # Expired self-stop park: drop it so pull-universe stops rehydrating it.
            snap.pop("disposition", None)
            snap.pop("dispositionAt", None)
        elif chain.get("disposition"):
            snap["disposition"] = chain["disposition"]
            # Keep the original stamp while the text is unchanged; else stamp now.
            snap["dispositionAt"] = chain.get("disposition_at") or now_iso
        art = github_artifact(chain)
        if art:
            snap["githubArtifactUrl"] = art
        next_state[thread] = snap

        counts["in_flight"] += 1
        counts[delta] = counts.get(delta, 0) + 1
        if state == "awaiting_us":
            counts["awaiting_us"] += 1
        if state == "silent":
            counts["silent"] += 1
        if state == "cost_stopped":
            counts["cost_stopped"] += 1
        if needs_nudge:
            counts["needs_nudge"] += 1
            counts["must_nudge"] += 1
        if nudge_cooldown:
            counts["nudge_cooldown"] += 1
        if escalate:
            counts["escalate"] += 1
        failed_at = parse_ts(chain.get("our_last_outbound")) if last_turn_failed(chain) else None
        if failed_at is not None and (now - failed_at).total_seconds() < RECENT_FAILURE_S:
            counts["recent_failed_turns"] += 1
            first = parse_ts(counts["first_recent_failure_at"])
            if first is None or failed_at < first:
                counts["first_recent_failure_at"] = chain.get("our_last_outbound")

    # Sort: 🆕 new + 🔼 updated first, then awaiting_us / silent, then same.
    order = {"new": 0, "updated": 1, "same": 2}
    rows.sort(key=lambda r: (order.get(r["delta"], 3), 0 if r["needs_nudge"] else 1, str(r["thread"])))

    return {"now": payload.get("now"), "rows": rows, "postmortems": postmortems, "summary": counts,
            "state": next_state}


def main():
    ap = argparse.ArgumentParser(description="supervise-issues deterministic scan core")
    ap.add_argument("--now", help="override 'now' (ISO-8601 with Z); else taken from stdin payload")
    args = ap.parse_args()

    raw = sys.stdin.read()
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as e:
        raise SystemExit(f"scan.py: stdin is not valid JSON: {e}")
    if args.now and not payload.get("now"):
        payload["now"] = args.now
    result = run(payload)
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
