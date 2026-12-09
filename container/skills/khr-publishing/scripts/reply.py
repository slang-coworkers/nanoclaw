"""Post the fixed-template replies khr owes on GitLab, once each, through the write guard.

    python3 reply.py owed --handover <khr-handover.json> [--execute]
    python3 reply.py rejections --queue <dir> [--execute]

``owed`` posts the replies the source bot still owed at cutover: the
``pendingReplies`` of a validated ``khr-handover/1`` manifest. The manifest holds
no reply text, so each reply is a fixed ASD-STE100 template chosen by the
reply's kind and its request's state. It ends with the source's own marker, so a
reply that the source did post is never posted again. An owed ``ack`` is a status
edit the source did not deliver: this publisher takes over that status note (its
id is the request's ``replyNoteId``) and moves it to the request's state (a job
that was still open at cutover stopped: ``failed``, plus the "stopped" reply).

``rejections`` empties intake's reply queue. Intake writes one
``khr-reply-request/1`` file per request into it:

- a request it rejected for a reason the author can fix (an empty command, a bad
  or unsupported model block) gets a fixed reply;
- a request it started (reason ``accepted``) gets the acknowledgement, so the
  author knows the bot saw the tag. Its form is the manifest's ``ackStyle``:
  ``note`` (the default: the source bot's status note, ``status_note.py``, at
  ``Job status: queued``), ``emoji`` (an "eyes" award on the request's own note)
  or ``note+emoji``. An acknowledgement is not an answer: the job's own reply
  follows. One whose request already has its final reply on GitLab
  (``publish.py`` journals it) is skipped;
- a request whose job the worker started (reason ``running``) moves its status
  note to ``running``;
- a request whose job stopped without an outcome, after intake's resumes did
  not help (reason ``stalled``), gets the source bot's failure reply: its job
  line ("khrbot job `<short id>` failed before completion:"), a fixed text and
  the source's ``failed`` marker for the request. It is the request's one
  terminal reply: one already on the thread (either bot's, or the job's own
  late finish) is the answer and nothing is posted, and a job that finishes
  later finds this one, so its publication writes nothing.

After either command, every status note whose request moved on (``running``, or
a final reply that ``publish.py`` journaled) is edited to the new state, once.

Each file is moved to ``done/`` or ``refused/`` after its run; a temporary GitLab
failure (429, 5xx, unreachable) leaves it queued for the next run.

Every reply:

- goes only to a note target in the manifest's job scope, on a private project,
  where the request's own note exists;
- is a template that passes the khr-ste-writing checker (checked again before
  each post; a missing checker refuses);
- is posted at most once: a journal entry and a marker that this account
  already posted on the thread both stop a repeat (for a status note: also one
  that the source bot posted for the same request);
- then marks the request's own to-do done (one to-do, by id).

Nothing is written without ``--execute`` and ``"publishEnabled": true`` in the
manifest; the gateway write key and stage C rules are the switch that lets the
write through.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "khr-job-prep" / "scripts"))
sys.path.insert(0, str(HERE.parents[1] / "khr-handover" / "scripts"))

import publish
import status_note
import validate_manifest
from khrjob import (
    JobError,
    load_ste_checker,
    read_json,
    reply_header,
    reply_marker,
    ste_findings,
)
from publish import (
    DEFAULT_MANIFEST,
    DEFAULT_ROOT,
    Api,
    PublishError,
    WriteGuard,
    award_eyes,
    check_note_target,
    final_posted,
    post_reply,
    read_log,
    resolve_discussion,
)

#: Replies for requests that intake rejected, by intake's reason.
REJECTED = {
    "empty-command": (
        "The bot did not start a job. Your note has no command after the mention. "
        "Write the command after the mention, then send the note again."
    ),
    "invalid-model-block": (
        "The bot did not start a job. The model block at the start of the command "
        "is not correct. Remove the block or use a model name from the list, then "
        "send the note again."
    ),
    "unknown-model": (
        "The bot did not start a job. The model block at the start of the command "
        "is not correct. Remove the block or use a model name from the list, then "
        "send the note again."
    ),
    "model-override-unsupported": (
        "The bot did not start a job. A model block is not supported at this time. "
        "Remove the block, then send the note again. The job then uses the default "
        "model."
    ),
}

#: Intake's reason for a request it started: the acknowledgement.
ACK_REASON = "accepted"
#: Intake's reason for a request whose job the worker started.
RUNNING_REASON = "running"
#: Intake's reason for a request whose job stopped without an outcome.
STALLED_REASON = "stalled"
#: The text after the source bot's failure line, for a job intake gave up on.
STALLED = (
    "The job for this request stopped before it was complete. "
    "To try again, send the command again."
)
#: The forms of the acknowledgement, set per install by the manifest's ``ackStyle``.
ACK_STYLES = ("note", "emoji", "note+emoji")
DEFAULT_ACK_STYLE = "note"

_MOVED = "The bot moved to a new system before it posted the result."
#: Replies the source bot owed, by the reply's kind.
OWED = {
    "complete": (
        f"The job for this request is complete. {_MOVED} "
        "The Draft merge requests for this request show the changes."
    ),
    "partial": (
        f"The job for this request is partly complete. {_MOVED} "
        "The Draft merge requests for this request show the changes."
    ),
    "failed": (
        f"The job for this request failed. {_MOVED} "
        "To try again, send the command again."
    ),
    "rejected": (
        "The bot did not accept this request. The bot moved to a new system before "
        "it posted the reason. To try again, send the command again."
    ),
    "stopped": (
        "The job for this request stopped when the bot moved to a new system. "
        "To try again, send the command again."
    ),
}
#: Request states in which an owed ``ack`` still means "this job stopped".
OPEN_STATES = ("queued", "running", "publish-pending")
#: The status note's final state for a handover request, by its manifest state.
#: A job still open at cutover stopped: ``failed``, as the source does on restart.
HANDOVER_STATE = {"done": "complete", "failed": "failed", "rejected": "rejected"}

REQUEST_KEYS = {
    "schema",
    "projectId",
    "noteableType",
    "noteableIid",
    "noteId",
    "reason",
}


def _text(check: Any, label: str, text: str) -> str:
    findings = ste_findings(check, label, text)
    if findings:
        raise PublishError(f"template {label} does not follow ASD-STE100: {findings}")
    return text


def _note(pid: int, kind: str, iid: int, note_id: int, body: str) -> dict[str, Any]:
    return {
        "projectId": pid,
        "kind": kind,
        "iid": iid,
        "noteId": note_id,
        "body": body,
    }


def _check(ctx: dict[str, Any], note: dict[str, Any]) -> None:
    check_note_target(
        ctx["reader"],
        ctx["manifest"],
        [],
        note["kind"],
        note["projectId"],
        note["iid"],
        own_mr=False,
        note_id=note["noteId"],
    )


def _send(
    ctx: dict[str, Any], note: dict[str, Any], marker: str, execute: bool
) -> dict[str, Any]:
    _check(ctx, note)
    if not execute:
        return {"status": "verified"}
    key = hashlib.sha256(marker.encode()).hexdigest()[:32]
    return {
        "status": "replied",
        **post_reply(ctx["root"], ctx["api"], key, note, marker),
    }


# --- owed: the source bot's unsent replies --------------------------------------


def owed(ctx: dict[str, Any], path: Path, execute: bool) -> list[dict[str, Any]]:
    doc = read_json(path)
    problems = validate_manifest.validate(doc)
    if problems:
        raise PublishError(f"handover manifest is not valid: {problems[:3]}")
    me = ctx["reader"]("GET", "/user", None)["id"]
    if doc["account"]["userId"] != me:
        raise PublishError("handover manifest is for another account")
    marker_rx = re.compile(doc["replyMarkerPattern"])
    requests = {r["jobId"]: r for r in doc["requests"] if r.get("jobId")}
    check = ctx["check"]
    out = []
    for item in doc["pendingReplies"]:
        marker = item["marker"]
        m = marker_rx.fullmatch(marker)
        assert m is not None  # validate() checked it
        reply_kind, req = m.group(1), requests[item["jobId"]]
        entry: dict[str, Any] = {"jobId": item["jobId"], "kind": reply_kind}
        if reply_kind == "ack":
            try:
                took = take_over(ctx, item, req, execute)
            except publish.RetryablePublishError as exc:
                took = {"status": "pending", "error": str(exc)[:300]}
            except PublishError as exc:
                took = {"status": "refused", "error": str(exc)[:300]}
            if req["state"] not in OPEN_STATES:
                out.append({**entry, **took})
                continue
            entry["statusNote"] = took
            reply_kind = "stopped"
            # The ack marker may already be on GitLab, on an older status. The
            # abandoned job's terminal reply uses the source's failed marker.
            marker = f"<!-- khrbot:failed:{item['jobId']} -->"
        body = _text(check, f"owed:{reply_kind}", OWED[reply_kind])
        kind = "issue" if item["noteableType"] == "Issue" else "mr"
        note = _note(item["projectId"], kind, item["noteableIid"], req["noteId"], body)
        if kind == "mr":
            # Reply in the source discussion, where the source looks for markers.
            parsed = validate_manifest.parse_job_id(item["jobId"])
            note["discussionId"] = (parsed or {}).get("discussionId")
        try:
            out.append({**entry, **_send(ctx, note, marker, execute)})
        except publish.RetryablePublishError as exc:
            out.append({**entry, "status": "pending", "error": str(exc)[:300]})
        except PublishError as exc:
            out.append({**entry, "status": "refused", "error": str(exc)[:300]})
    return out


def take_over(
    ctx: dict[str, Any], item: dict[str, Any], req: dict[str, Any], execute: bool
) -> dict[str, Any]:
    """Adopt the source's status note of a handover request; ``sync`` edits it."""
    sid = req.get("replyNoteId")
    if sid is None:
        return {"status": "skipped", "why": "the source posted no status note"}
    state = HANDOVER_STATE.get(req["state"], "failed")
    kind = "issue" if item["noteableType"] == "Issue" else "mr"
    note = _note(item["projectId"], kind, item["noteableIid"], req["noteId"], "")
    _check(ctx, note)
    out = {"statusNote": sid, "state": state}
    if not execute:
        return {**out, "status": "verified"}
    pid, nid = item["projectId"], req["noteId"]
    # The wanted state first: a run interrupted after the adoption still has it.
    status_note.want(ctx["root"], pid, nid, state)
    if status_note.ledger(read_log(ctx["root"])).get((pid, nid), {}).get("note"):
        return {**out, "status": "adopted", "repeat": True}
    status_note.adopt(ctx["root"], note, item["jobId"], sid)
    return {**out, "status": "adopted"}


# --- acknowledgements: requests intake started ----------------------------------


def ack(ctx: dict[str, Any], req: dict[str, Any], execute: bool) -> dict[str, Any]:
    """The acknowledgement in the install's ``ackStyle``, once; never an answer."""
    pid, nid = req["projectId"], req["noteId"]
    style = ctx["ackStyle"]
    log = read_log(ctx["root"])
    book = status_note.ledger(log).get((pid, nid), {})
    final = final_posted(log, pid, nid)
    parts = style.split("+")
    note = _note(pid, req["noteableType"], req["noteableIid"], nid, "")
    if final and not book.get("note"):
        out = {"status": "skipped", "style": style, "why": "final reply covers it"}
        if "note" in parts and execute:
            # A status note posted before an interruption is still moved to the
            # final state; none is posted now.
            _check(ctx, note)
            target = resolve_discussion(ctx["reader"], note)
            found = status_note.recover(
                ctx["root"], ctx["api"], target, ctx["deployment"]
            )
            if found:
                out["note"] = found
        return out
    out: dict[str, Any] = {"style": style}
    if "note" in parts:
        _check(ctx, note)
        if book.get("note"):
            out["note"] = {
                "status": "repeat",
                "statusNote": book["note"]["statusNoteId"],
            }
        else:
            target = resolve_discussion(ctx["reader"], note)
            state = book.get("want") or "queued"
            _text(ctx["check"], "ack", status_note.text(target, state))
            status_note.source_key(ctx["deployment"], target)  # refuses early
            out["note"] = (
                {
                    "status": "posted",
                    **status_note.post(
                        ctx["root"], ctx["api"], target, ctx["deployment"], state
                    ),
                }
                if execute
                else {"status": "verified"}
            )
        if execute:
            status_note.want(ctx["root"], pid, nid, "queued")
    if "emoji" in parts and not final:
        _check(ctx, note)
        out["emoji"] = (
            award_eyes(ctx["root"], ctx["api"], f"ack-award:p{pid}:n{nid}", note)
            if execute
            else {"status": "verified"}
        )
    return {**out, "status": "acknowledged" if execute else "verified"}


def stalled(ctx: dict[str, Any], req: dict[str, Any], execute: bool) -> dict[str, Any]:
    """The source bot's failure reply for a job intake gave up on, once (module doc)."""
    note = _note(
        req["projectId"], req["noteableType"], req["noteableIid"], req["noteId"], ""
    )
    _check(ctx, note)
    target = resolve_discussion(ctx["reader"], note)
    key = publish.note_source_key(ctx["manifest"], target)
    header = reply_header(publish.note_request(target), "blocked")
    body = header + "\n\n" + _text(ctx["check"], STALLED_REASON, STALLED)
    out = _send(ctx, {**target, "body": body}, reply_marker("failed", key), execute)
    if execute:
        # The status note shows the answer on GitLab: an earlier one's, if any.
        publish.log_final(ctx["root"], target, out.get("answeredAs") or "failed")
    return out


def running(ctx: dict[str, Any], req: dict[str, Any], execute: bool) -> dict[str, Any]:
    """The worker started the job: its status note moves to ``running`` (``sync``)."""
    if execute:
        status_note.want(ctx["root"], req["projectId"], req["noteId"], "running")
    return {"status": "recorded" if execute else "verified"}


# --- rejections: requests intake did not start ----------------------------------


def parse_request(raw: bytes) -> dict[str, Any]:
    try:
        req = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PublishError("reply request is not JSON") from exc
    if not isinstance(req, dict) or set(req) != REQUEST_KEYS:
        raise PublishError(f"reply request must hold exactly {sorted(REQUEST_KEYS)}")
    if req["schema"] != "khr-reply-request/1":
        raise PublishError("unsupported reply request schema")
    if req["noteableType"] not in ("issue", "mr"):
        raise PublishError("reply request noteableType must be issue or mr")
    if not all(
        publish._positive(req[k]) for k in ("projectId", "noteableIid", "noteId")
    ):
        raise PublishError("reply request ids must be positive integers")
    if req["reason"] not in REJECTED and req["reason"] not in (
        ACK_REASON,
        RUNNING_REASON,
        STALLED_REASON,
    ):
        raise PublishError(f"no reply for reason {req['reason']!r}")
    return req


def rejections(ctx: dict[str, Any], queue: Path, execute: bool) -> list[dict[str, Any]]:
    out = []
    for path in sorted(queue.glob("*.json")):
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as fh:
            raw = fh.read(4097)
        entry: dict[str, Any] = {"file": path.name}
        try:
            if len(raw) > 4096:
                raise PublishError("reply request is too large")
            req = parse_request(raw)
            entry["reason"] = req["reason"]
            if req["reason"] == ACK_REASON:
                entry.update(ack(ctx, req, execute))
            elif req["reason"] == RUNNING_REASON:
                entry.update(running(ctx, req, execute))
            elif req["reason"] == STALLED_REASON:
                entry.update(stalled(ctx, req, execute))
            else:
                body = _text(ctx["check"], req["reason"], REJECTED[req["reason"]])
                note = _note(
                    req["projectId"],
                    req["noteableType"],
                    req["noteableIid"],
                    req["noteId"],
                    body,
                )
                marker = (
                    f"<!-- khr-reply:rejected:p{req['projectId']}:n{req['noteId']} -->"
                )
                entry.update(_send(ctx, note, marker, execute))
            settled = "done"
        except publish.RetryablePublishError as exc:
            # 429, 5xx or unreachable: the request stays queued for the next run.
            out.append({**entry, "status": "pending", "error": str(exc)[:300]})
            continue
        except PublishError as exc:
            entry.update({"status": "refused", "error": str(exc)[:300]})
            settled = "refused"
        if execute:
            (queue / settled).mkdir(exist_ok=True, mode=0o700)
            os.replace(path, queue / settled / path.name)
        out.append(entry)
    return out


# --- CLI -------------------------------------------------------------------------


def run(
    args: argparse.Namespace,
    api: Api | None = None,
    manifest_path: str = DEFAULT_MANIFEST,
) -> dict[str, Any]:
    manifest = read_json(Path(manifest_path))
    if manifest.get("schema") != 1:
        raise PublishError("unsupported manifest schema")
    root = Path(manifest.get("publishRoot", DEFAULT_ROOT))
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    api = api or publish.gitlab_api(manifest["gitlabUrl"])
    execute = bool(args.execute) and manifest.get("publishEnabled") is True
    style = manifest.get("ackStyle", DEFAULT_ACK_STYLE)
    if style not in ACK_STYLES:
        raise PublishError(f"manifest ackStyle must be one of {list(ACK_STYLES)}")
    ctx = {
        "manifest": manifest,
        "root": root,
        "api": api,
        "reader": WriteGuard(api),  # reads only
        "check": load_ste_checker(),  # a missing checker refuses every reply
        "ackStyle": style,
        "deployment": status_note.deployment(manifest),
    }
    lock = os.open(root / ".lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if args.cmd == "owed":
            replies = owed(ctx, Path(args.handover), execute)
        else:
            replies = rejections(ctx, Path(args.queue), execute)
        statuses = status_note.sync(root, api, execute)
    finally:
        os.close(lock)
    result: dict[str, Any] = {
        "replies": replies,
        "statusNotes": statuses,
        "executed": execute,
    }
    if args.execute and not execute:
        result["reason"] = "publishing is not enabled on this install"
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("owed")
    o.add_argument("--handover", required=True)
    o.add_argument("--execute", action="store_true")
    r = sub.add_parser("rejections")
    r.add_argument("--queue", required=True)
    r.add_argument("--execute", action="store_true")
    args = ap.parse_args(argv)
    try:
        result = run(args)
    except (PublishError, JobError, OSError, KeyError, ValueError, TypeError) as exc:
        print("KHR_REPLY=" + json.dumps({"status": "refused", "error": str(exc)[:500]}))
        return 2
    print("KHR_REPLY=" + json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
