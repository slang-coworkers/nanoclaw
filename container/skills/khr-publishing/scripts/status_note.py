"""The status note: the source bot's acknowledgement of a request, edited as its job moves on.

The source bot answers each request it starts with one note in the requester's
thread (for an MR request: in the request's own discussion) and edits that same
note at each milestone. This publisher keeps that note exactly. Its body:

    khrbot accepted this request as `<short id>`.

    Job status: <state>

    <!-- khrbot:ack:<source key> -->

- The source key is ``<deployment>:p<project>:issue-note:<note>`` or
  ``<deployment>:p<project>:merge-request-discussion-note:<mr iid>:<discussion>:<note>``.
  ``<deployment>`` is the manifest's ``deploymentId`` (default
  ``khrbot-production``, the source bot's own), so a request has one key, on
  either bot.
- The short id is ``p<project>-i<iid>-note-<note>`` (issue) or
  ``p<project>-i<iid>-mr-note-<note>`` (MR).
- Both come from ``khrjob`` (``source_key``, ``short_id``, ``deployment_id``):
  the same formulas as the job's branch name and its final reply.
- The state is one of the source's words: ``queued`` (intake started the
  request), ``running`` (the worker prepared the job), then ``complete``,
  ``failed`` or ``rejected`` (the job's final reply is on GitLab). The state
  never moves back.

One note per source key, never two: before a post, the thread is read for a
note by this account whose trailing marker is the key's ack marker. Such a note
(also one that the source bot posted before the cutover) is adopted, not posted
again. An edit changes only the ``Job status:`` line. It is made only on a note
that this account wrote, that ends with this request's ack marker and that has
the exact form above, all read back (``GET``) just before the ``PUT``.

Everything is journaled in ``publish-log.jsonl``, under the publisher lock:
``status-want`` (a state the note must show), ``final`` (``publish.py``: the
final reply is on GitLab, with its state), ``status-note`` (the note and its id)
and ``status-sent`` (the state the note shows, or an edit that was refused).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(
    0, str(Path(__file__).resolve().parents[2] / "khr-job-prep" / "scripts")
)

from khrjob import JobError, deployment_id
from khrjob import short_id as _job_short_id
from khrjob import source_key as _job_source_key
from publish import (
    Api,
    PublishError,
    RetryablePublishError,
    WriteGuard,
    _list,
    _positive,
    append_log,
    mark_todo,
    note_request,
    notes_path,
    read_log,
)
from write_policy import MAX_WRITES_PER_RUN, STATUS_NOTE

#: The source bot's state words, by rank: the note never moves to a lower rank.
RANK = {"queued": 0, "running": 1, "complete": 2, "failed": 2, "rejected": 2}
_STATUS_LINE = re.compile(r"^Job status: ([a-z]+)$", re.MULTILINE)
_WANTS = ("status-want", "final")


def deployment(manifest: dict[str, Any]) -> str:
    try:
        return deployment_id(manifest)
    except JobError as exc:
        raise PublishError(str(exc)) from None


def source_key(dep: str, note: dict[str, Any]) -> str:
    """The source bot's job id for the request that ``note`` answers."""
    try:
        return _job_source_key(note_request(note), dep)
    except JobError as exc:
        raise PublishError(f"no source key for the status note: {exc}") from None


def short_id(note: dict[str, Any]) -> str:
    try:
        return _job_short_id(note_request(note))
    except JobError as exc:
        raise PublishError(f"no short id for the status note: {exc}") from None


def marker(key: str) -> str:
    return f"<!-- khrbot:ack:{key} -->"


def text(note: dict[str, Any], state: str) -> str:
    """The note's prose, without the marker: what the STE checker reads."""
    return (
        f"khrbot accepted this request as `{short_id(note)}`.\n\nJob status: {state}\n"
    )


def render(note: dict[str, Any], key: str, state: str) -> str:
    return f"{text(note, state)}\n{marker(key)}"


def _shown(body: Any) -> str | None:
    """The state a status note shows, or None when it does not have the exact form."""
    if not isinstance(body, str) or not STATUS_NOTE.fullmatch(body):
        return None
    m = _STATUS_LINE.search(body)
    return m.group(1) if m and m.group(1) in RANK else None


def ledger(log: list[dict[str, Any]]) -> dict[tuple[int, int], dict[str, Any]]:
    """Per request (project, note): its status note, the state wanted and the state shown."""
    out: dict[tuple[int, int], dict[str, Any]] = {}
    for e in log:
        kind = e.get("kind")
        if kind not in (*_WANTS, "status-note", "status-sent"):
            continue
        key = (e.get("projectId"), e.get("noteId"))
        if not all(map(_positive, key)):
            continue
        row = out.setdefault(key, {"note": None, "want": None, "shown": None})
        state = e.get("state")
        if kind in _WANTS:
            if state in RANK and (
                row["want"] is None or RANK[state] > RANK[row["want"]]
            ):
                row["want"] = state
        elif kind == "status-note":
            row["note"] = e
        elif state in RANK:
            row["shown"] = state
    return out


def want(root: Path, project_id: int, note_id: int, state: str) -> None:
    """Journal a state that the request's status note must show."""
    if state not in RANK:
        raise PublishError(f"unknown job state {state!r}")
    append_log(
        root,
        {
            "kind": "status-want",
            "projectId": project_id,
            "noteId": note_id,
            "state": state,
        },
    )


def _record(
    root: Path, note: dict[str, Any], key: str, note_id: int, shown: str | None
) -> None:
    pid, nid = note["projectId"], note["noteId"]
    target = {k: note[k] for k in ("projectId", "kind", "iid", "noteId")}
    append_log(
        root,
        {
            "kind": "status-note",
            "projectId": pid,
            "noteId": nid,
            "target": target,
            "statusNoteId": note_id,
            "sourceKey": key,
        },
    )
    if shown is not None:
        append_log(
            root,
            {"kind": "status-sent", "projectId": pid, "noteId": nid, "state": shown},
        )


def find(api: Api, note: dict[str, Any], key: str, me: int) -> dict[str, Any] | None:
    """The oldest note by this account in the request's thread that ends with the ack marker."""
    path = notes_path(note)
    if "/discussions/" in path:
        found = api("GET", path.removesuffix("/notes"), None)
        if not isinstance(found, dict) or not isinstance(found.get("notes"), list):
            raise PublishError("the request's discussion does not exist")
        thread = found["notes"]
    else:
        thread = _list(api, f"{path}?sort=asc&order_by=created_at")
    mk = marker(key)
    for n in thread:
        if (n.get("author") or {}).get("id") == me and str(
            n.get("body", "")
        ).rstrip().endswith(mk):
            return n
    return None


def post(
    root: Path, api: Api, note: dict[str, Any], dep: str, state: str
) -> dict[str, Any]:
    """Post the request's status note at ``state``, or adopt the one already there.

    ``note`` is the request's own note (project, kind, iid, note id) and, for an
    MR, its discussion. Then the request's to-do is marked done.
    """
    key = source_key(dep, note)
    guard = WriteGuard(api, {"mergeRequests": [], "pushes": [], "note": note})
    me = guard("GET", "/user", None)["id"]
    found = find(guard, note, key, me)
    if found is None:
        append_log(root, {"kind": "status-intent", "sourceKey": key})
        created = guard("POST", notes_path(note), {"body": render(note, key, state)})
        if isinstance(created, dict) and _positive(created.get("id")):
            found = {"id": created["id"], "body": render(note, key, state)}
        else:
            found = find(guard, note, key, me)
        if found is None:
            raise PublishError("the posted status note is not on the thread")
        adopted = False
    else:
        adopted = True
    if not _positive(found.get("id")):
        raise PublishError("the status note has no id")
    _record(root, note, key, found["id"], _shown(found.get("body")))
    return {
        "statusNote": found["id"],
        "adopted": adopted,
        **mark_todo(guard, root, f"status:{key}", note),
    }


def recover(
    root: Path, api: Api, note: dict[str, Any], dep: str
) -> dict[str, Any] | None:
    """Adopt the request's status note if it is already on the thread; never post."""
    key = source_key(dep, note)
    guard = WriteGuard(api)  # reads only
    me = guard("GET", "/user", None)["id"]
    found = find(guard, note, key, me)
    if found is None or not _positive(found.get("id")):
        return None
    _record(root, note, key, found["id"], _shown(found.get("body")))
    return {"statusNote": found["id"], "adopted": True}


def adopt(root: Path, note: dict[str, Any], key: str, status_note_id: int) -> None:
    """Take over a status note the source bot posted (its id from the handover)."""
    if not _positive(status_note_id):
        raise PublishError("a status note id must be a positive integer")
    _record(root, note, key, status_note_id, None)


def edit(root: Path, api: Api, entry: dict[str, Any], state: str) -> dict[str, Any]:
    """Move one status note to ``state``: read it back, then change its status line."""
    t = entry["target"]
    coll = "issues" if t["kind"] == "issue" else "merge_requests"
    sid = entry["statusNoteId"]
    path = f"/projects/{int(t['projectId'])}/{coll}/{int(t['iid'])}/notes/{int(sid)}"
    guard = WriteGuard(api)
    me = guard("GET", "/user", None)["id"]
    cur = guard("GET", path, None)
    if not isinstance(cur, dict) or cur.get("id") != sid:
        raise PublishError(f"status note {sid} is not on the request's thread")
    if (cur.get("author") or {}).get("id") != me:
        raise PublishError(f"status note {sid} is not by this account")
    body = cur.get("body")
    if not isinstance(body, str) or not body.rstrip().endswith(
        marker(entry["sourceKey"])
    ):
        raise PublishError(f"status note {sid} does not end with the request's marker")
    shown = _shown(body)
    if shown is None:
        raise PublishError(f"status note {sid} does not have the status note form")
    if RANK[shown] >= RANK[state]:
        state = shown  # GitLab is already there or further on: never back
    new = _STATUS_LINE.sub(f"Job status: {state}", body, count=1)
    if new != body:
        guard.allow_edit(path)
        append_log(root, {"kind": "status-edit-intent", "path": path, "state": state})
        guard("PUT", path, {"body": new})
    append_log(
        root,
        {
            "kind": "status-sent",
            "projectId": t["projectId"],
            "noteId": t["noteId"],
            "state": state,
        },
    )
    return {"statusNote": sid, "edited": new != body}


def due(
    log: list[dict[str, Any]],
) -> list[tuple[tuple[int, int], dict[str, Any]]]:
    """The requests whose status note must move forward, in (project, note) order.

    A request is due when its status note is known, a state is wanted, and that
    state is ahead of the one the note shows. ``sync`` edits these; the reply
    gate (``reply_gate.py``) wakes the publisher while any is left.
    """
    out = []
    for key, row in sorted(ledger(log).items()):
        wanted, shown = row["want"], row["shown"]
        if row["note"] is None or wanted is None or wanted == shown:
            continue
        if shown is not None and RANK[wanted] <= RANK[shown]:
            continue
        out.append((key, row))
    return out


def sync(root: Path, api: Api, execute: bool) -> list[dict[str, Any]]:
    """Move every status note to the state its request wants, if that is a step forward.

    A temporary GitLab failure leaves the edit for the next run. A refused edit
    (the note is gone, or not this account's, or not a status note) is journaled
    and not tried again for that state. At most ``MAX_WRITES_PER_RUN`` notes are
    edited in one run; the rest wait for the next.
    """
    out: list[dict[str, Any]] = []
    for (pid, nid), row in due(read_log(root)):
        entry, wanted = row["note"], row["want"]
        if len(out) >= MAX_WRITES_PER_RUN:
            break
        item = {"projectId": pid, "noteId": nid, "state": wanted}
        if not execute:
            out.append({**item, "status": "verified"})
            continue
        try:
            out.append({**item, "status": "edited", **edit(root, api, entry, wanted)})
        except RetryablePublishError as exc:
            out.append({**item, "status": "pending", "error": str(exc)[:300]})
        except PublishError as exc:
            append_log(
                root,
                {
                    "kind": "status-sent",
                    "projectId": pid,
                    "noteId": nid,
                    "state": wanted,
                    "refused": str(exc)[:200],
                },
            )
            out.append({**item, "status": "refused", "error": str(exc)[:300]})
    return out
