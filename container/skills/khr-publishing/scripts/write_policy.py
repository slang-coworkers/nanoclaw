"""The publisher's write allowlist: the only GitLab writes ``publish.py`` may make.

This is the in-process half of the guard on publisher writes. The gateway half is
the ``khr-publisher`` rule list in ``container/spines/khr/gateway-rules.json``;
``tests/test_gateway_rules.py`` checks that the two agree.

``publish.py`` and ``reply.py`` make exactly these kinds of write:

- a smart-HTTP ``git push`` (``git-receive-pack``) of one job branch
  (``codex/khrbot-<deployment>-<short id>-<digest>``, the source bot's naming),
  leased, never a delete or a bare force; or a leased fast-forward of the
  existing source branch of an open MR the bot account owns (a follow-up that
  continues its change set), never a branch creation;
- ``POST /projects/<id>/merge_requests`` to create a Draft MR from a job branch,
  titled ``Draft: khrbot: <source title>``;
- ``POST /projects/<id>/(issues|merge_requests)/<iid>/notes`` for the job note,
  a reply for a request that ended without a publish, or the status note (the
  acknowledgement);
- ``PUT /projects/<id>/(issues|merge_requests)/<iid>/notes/<note>`` with only a
  ``body`` that is a status note (``STATUS_NOTE``): the edit of its ``Job
  status:`` line as the job moves on;
- ``POST /todos/<id>/mark_as_done`` for the one to-do of the request that just
  ended (never ``POST /todos/mark_as_done``, which marks every to-do done);
- ``POST /projects/<id>/(issues|merge_requests)/<iid>/notes/<note>/award_emoji``
  with exactly ``{"name": "eyes"}``: the emoji acknowledgement on a request's
  own note (``ackStyle`` ``emoji`` or ``note+emoji``).

Everything else is refused before it reaches the network: every other
``PUT``, every ``PATCH`` and ``DELETE``, every other ``POST``, and, whatever the
method, every
approve, unapprove, approval-rule, merge, rebase or auto-merge endpoint. A bot
never approves or merges an MR (owner rule).

The static shape check here is not the whole guard. ``publish.WriteGuard`` also
binds each allowed write to the verified plan (the exact project, note target,
URL, branch and head) and to a per-run budget.
"""

from __future__ import annotations

import re
import urllib.parse
from typing import Any

#: API writes, as (method, path regex, kind). Paths are relative to ``/api/v4``
#: and have no query string. Project ids are numeric: publish.py writes by id.
API_WRITES: tuple[tuple[str, re.Pattern[str], str], ...] = (
    ("POST", re.compile(r"^/projects/[1-9][0-9]*/merge_requests$"), "mr"),
    (
        "POST",
        re.compile(
            r"^/projects/[1-9][0-9]*/(?:issues/[1-9][0-9]*|merge_requests/"
            r"[1-9][0-9]*(?:/discussions/[0-9a-f]{1,64})?)/notes$"
        ),
        "note",
    ),
    ("POST", re.compile(r"^/todos/[1-9][0-9]*/mark_as_done$"), "todo"),
    (
        "POST",
        re.compile(
            r"^/projects/[1-9][0-9]*/(?:issues|merge_requests)/[1-9][0-9]*"
            r"/notes/[1-9][0-9]*/award_emoji$"
        ),
        "award",
    ),
    (
        "PUT",
        re.compile(
            r"^/projects/[1-9][0-9]*/(?:issues|merge_requests)/[1-9][0-9]*"
            r"/notes/[1-9][0-9]*$"
        ),
        "edit",
    ),
)

#: The only award emoji the publisher may give: the acknowledgement.
ACK_EMOJI = "eyes"

#: The only note body an edit may write: the source bot's status note, whose
#: ``Job status:`` line changes as the job moves on (``status_note.py``).
STATUS_NOTE = re.compile(
    r"khrbot accepted this request as `[^`\n]+`\.\n\n"
    r"Job status: [a-z]+\n\n"
    r"<!-- khrbot:ack:[A-Za-z0-9._:-]+ -->"
)

#: Path segments that approve, merge or change approval state. Refused for every
#: method, also when they appear percent-encoded.
FORBIDDEN_SEGMENTS = (
    "approve",
    "unapprove",
    "approvals",
    "approval_rules",
    "approval_settings",
    "reset_approvals",
    "merge",
    "merge_when_pipeline_succeeds",
    "cancel_merge_when_pipeline_succeeds",
    "rebase",
)
_FORBIDDEN = re.compile(r"/(" + "|".join(FORBIDDEN_SEGMENTS) + r")(/|$)", re.IGNORECASE)

#: A job branch the publisher creates (and the source of every MR it creates):
#: ``codex/khrbot-<deployment>-p<P>-i<IID>-[mr-]note-<N>-<12 hex>``, as the
#: source bot named its branches. ``publish.py`` binds the exact name.
TOPIC_REF = re.compile(
    r"^refs/heads/codex/khrbot-[A-Za-z0-9][A-Za-z0-9._-]{0,63}"
    r"-p[0-9]{1,12}-i[0-9]{1,12}-(?:mr-)?note-[0-9]{1,15}-[0-9a-f]{12}$"
)
#: Every MR the publisher creates has this title prefix, as the source bot's had.
MR_TITLE_PREFIX = "Draft: khrbot: "
#: The existing source branch of an owned MR that a follow-up continues. Only an
#: update of a branch that exists: the lease names its current tip.
CONTINUED_REF = re.compile(
    r"^refs/heads/(?!-)(?!.*\.\.)(?!.*//)(?!.*@\{)(?!.*\.lock(?:/|$))"
    r"[A-Za-z0-9._/-]{1,200}(?<![/.])$"
)
#: Branch names a continued push never updates, whatever the plan says.
NEVER_CONTINUED = frozenset({"main", "master", "HEAD"})
_SHA = re.compile(r"^[0-9a-f]{40}$")

#: Exact body keys per write kind; anything more (``merge_when_pipeline_succeeds``,
#: ``approvals_before_merge``, ``assignee_ids``…) is refused.
BODY_KEYS = {
    "mr": {"source_branch", "target_branch", "title", "remove_source_branch", "squash"},
    "note": {"body"},
    "todo": set(),
    "award": {"name"},
    "edit": {"body"},
}

#: Hard ceiling on writes in one run, whatever the plan says.
MAX_WRITES_PER_RUN = 32


class WriteRefused(Exception):
    """A request outside the publisher's write allowlist."""


def _views(path: str) -> list[str]:
    bare = path.split("?", 1)[0].split("#", 1)[0]
    views = [bare]
    for _ in range(4):
        nxt = urllib.parse.unquote(views[-1])
        if nxt == views[-1]:
            break
        views.append(nxt)
    return views


def check_api(method: str, path: str, body: dict[str, Any] | None) -> str | None:
    """Return the write kind (``mr``/``note``/``todo``/``award``/``edit``), None for a read, or raise WriteRefused."""
    method = method.upper()
    # Reads name a project by its quoted path (``grp%2Fdocs``), so only the path
    # as sent is checked for them; writes are by numeric id, so every decoded view.
    views = _views(path) if method != "GET" else _views(path)[:1]
    if any(_FORBIDDEN.search(v) for v in views):
        raise WriteRefused(
            f"{method} {path.split('?')[0]}: approve and merge endpoints are never called"
        )
    if method == "GET":
        return None
    bare = path.split("?", 1)[0]
    if bare != path:
        raise WriteRefused(f"{method} {bare}: a write takes no query string")
    for m, pattern, kind in API_WRITES:
        if method == m and pattern.match(bare):
            if kind == "todo":
                if body:
                    raise WriteRefused(f"{method} {bare}: takes no body")
                return kind
            if not isinstance(body, dict) or set(body) != BODY_KEYS[kind]:
                raise WriteRefused(
                    f"{method} {bare}: body keys are not exactly {sorted(BODY_KEYS[kind])}"
                )
            if kind == "mr":
                _check_mr_body(body)
            elif kind == "award":
                if body["name"] != ACK_EMOJI:
                    raise WriteRefused(f"the only award emoji is {ACK_EMOJI!r}")
            elif not isinstance(body["body"], str):
                raise WriteRefused("note body must be text")
            elif kind == "edit" and not STATUS_NOTE.fullmatch(body["body"]):
                raise WriteRefused("an edit writes only a status note")
            return kind
    raise WriteRefused(f"{method} {bare} is not in the publisher write allowlist")


def _check_mr_body(body: dict[str, Any]) -> None:
    source = body["source_branch"]
    if not isinstance(source, str) or not TOPIC_REF.match(f"refs/heads/{source}"):
        raise WriteRefused("an MR source branch must be a codex/khrbot-* job branch")
    if body["remove_source_branch"] is not False or body["squash"] is not False:
        raise WriteRefused("an MR must keep its source branch and not squash")
    title = body["title"]
    if not isinstance(title, str) or not title.startswith(MR_TITLE_PREFIX):
        raise WriteRefused(f"an MR must be created as a Draft titled {MR_TITLE_PREFIX!r}")


def check_push(refspec: str, lease: str) -> None:
    """A push is ``<sha>:refs/heads/<branch>`` with a lease on that ref.

    The branch is a ``codex/khrbot-*`` job branch (the lease may say "must not
    exist"), or the existing source branch of an owned MR that a follow-up
    continues: then the lease must name the branch's current tip, so the push
    can only update a branch that exists, never create one. ``main``,
    ``master`` and ``HEAD`` are never continued. Which branch and which tip is
    bound by ``publish.WriteGuard`` to the verified plan.
    """
    src, sep, dst = refspec.partition(":")
    if not sep or src.startswith("+") or not _SHA.match(src):
        raise WriteRefused(
            f"push {refspec!r} is not a fast-forward of a khr topic branch"
        )
    ref, sep, expect = lease.partition(":")
    if not sep or ref != dst or (expect and not _SHA.match(expect)):
        raise WriteRefused("a push must be leased against the verified topic tip")
    if TOPIC_REF.match(dst):
        return
    branch = dst.removeprefix("refs/heads/")
    if not CONTINUED_REF.match(dst) or branch in NEVER_CONTINUED:
        raise WriteRefused(
            f"push {refspec!r} is not a fast-forward of a khr topic branch"
        )
    if not expect:
        raise WriteRefused(
            "a push to an existing MR branch must be leased against its current tip"
        )
