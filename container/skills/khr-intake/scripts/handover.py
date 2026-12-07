"""Consume the source bot's handover manifest (schema ``khr-handover/1``).

``validate`` checks the whole file strictly and returns it parsed. ``apply``
writes it into the intake state in one transaction. Nothing is written when
any check fails.

Rules:

- an unknown schema, an unknown or missing field, a wrong type, or a duplicate
  ``(projectId, noteId)`` refuses the file;
- the account must equal the configured account;
- the manifest's ``activationAfter`` becomes the intake boundary. It must equal
  the configured boundary and any boundary already in the state;
- every request is recorded as seen. Terminal states are ignored forever.
  Non-terminal states become ``handover-open``: never injected automatically,
  and listed by ``status``;
- a key that intake already injected must name the same issue or MR. Otherwise
  the file is refused;
- a request's ``jobId`` is ``<dep>:p<project>:issue-note:<note>`` or
  ``<dep>:p<project>:merge-request-discussion-note:<mr>:<discussion>:<note>``
  and must match the request's project, note type, note id and MR iid.
  ``<dep>`` in every job id (requests, pending replies, publications) must
  equal ``source.deploymentId``. A request's job id is
  null exactly when the state is ``superseded``;
- ``replyMarkerPattern`` must equal ``REPLY_MARKER_PATTERN`` exactly. Each
  pending reply's marker must fully match it, and its job id must equal the
  reply's ``jobId`` and name a request. A job can have one pending reply per
  kind (for example an ``ack`` and a ``failed``); replies are keyed by
  (projectId, jobId, kind);
- ``publications`` (required, may be empty, sorted by jobId, projectId,
  repository; (jobId, projectId) unique; each jobId names a request;
  ``mr-open`` needs ``pushed`` and an MR iid) are the source bot's records of pushes and Draft MRs. They are
  stored so ``status`` can list them, and never acted on. ``mr-open`` only
  means the source recorded a Draft MR: it never records a later close or
  merge, so the state is unverified. Anything that acts on one must first
  check the MR on GitLab; that is publisher / go-live work;
- each pending reply must name its request's project, issue or MR. Pending
  replies are a snapshot per deployment: an import replaces the stored
  pending replies of its own ``source.deploymentId`` and no other's. Every
  stored request, reply and publication records its deployment;
- importing the same file again changes nothing.

This is the consumer side of the contract. The exporter's validator
(``khr-handover/scripts/validate_manifest.py``) lives on another branch; the two
can be unified after both merge.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from typing import Any

from sources import parse_ts
from state import StateError, Store, now_iso

SCHEMA = "khr-handover/1"
TERMINAL = frozenset({"done", "failed", "rejected", "superseded"})
OPEN = frozenset({"queued", "running", "publish-pending"})
NOTEABLE = frozenset({"Issue", "MergeRequest"})
PUBLICATION_STATUS = frozenset({"pushed", "mr-open", "unpushed", "failed"})
PUBLICATION_FIELDS = {
    "jobId",
    "projectId",
    "repository",
    "topicBranch",
    "targetBranch",
    "committedSha",
    "pushed",
    "mergeRequestIid",
    "status",
}
# The exporter's constant (khr-handover/scripts/validate_manifest.py), byte for
# byte. The manifest must carry exactly this string. Group 1 is the reply kind,
# group 2 the job id.
_SOURCE_JOB_ID = (
    r"[A-Za-z0-9._-]+:p[0-9]+:(?:issue-note:[0-9]+"
    r"|merge-request-discussion-note:[0-9]+:[0-9a-f]+:[0-9]+)"
)
REPLY_MARKER_PATTERN = (
    rf"<!-- khrbot:(ack|complete|failed|rejected|partial):({_SOURCE_JOB_ID}) -->"
)
_MARKER = re.compile(REPLY_MARKER_PATTERN)
_JOB_ID = re.compile(
    r"(?P<dep>[A-Za-z0-9._-]+):p(?P<pid>[0-9]+):(?:issue-note:(?P<inote>[0-9]+)"
    r"|merge-request-discussion-note:(?P<mr>[0-9]+):[0-9a-f]+:(?P<mnote>[0-9]+))"
)
_HEX64 = re.compile(r"[0-9a-f]{64}")
_ISO_Z = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z")


class ManifestError(ValueError):
    pass


def _keys(obj: Any, where: str, required: set[str]) -> dict[str, Any]:
    if not isinstance(obj, dict):
        raise ManifestError(f"{where} must be an object")
    missing = required - obj.keys()
    extra = obj.keys() - required
    if missing:
        raise ManifestError(f"{where} lacks {sorted(missing)}")
    if extra:
        raise ManifestError(f"{where} has unknown fields {sorted(extra)}")
    return obj


def _int(value: Any, where: str, nullable: bool = False) -> int | None:
    if value is None and nullable:
        return None
    if type(value) is not int or value <= 0:
        raise ManifestError(f"{where} must be a positive integer")
    return value


def _str(value: Any, where: str, nullable: bool = False) -> str | None:
    if value is None and nullable:
        return None
    if not isinstance(value, str) or not value:
        raise ManifestError(f"{where} must be a non-empty string")
    return value


def _ts(value: Any, where: str) -> datetime:
    try:
        return parse_ts(_str(value, where))
    except (TypeError, ValueError):
        raise ManifestError(f"{where} must be ISO-8601 with a timezone") from None


def validate(raw: bytes, account: dict[str, Any], boundary: datetime) -> dict[str, Any]:
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ManifestError("manifest is not UTF-8 JSON") from None
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        raise ManifestError(f"unknown manifest schema (want {SCHEMA})")
    _keys(
        doc,
        "manifest",
        {
            "schema",
            "source",
            "activationAfter",
            "account",
            "requests",
            "pendingReplies",
            "publications",
            "replyMarkerPattern",
        },
    )
    src = _keys(
        doc["source"],
        "source",
        {"deploymentId", "stateSha256", "exportedAt", "sourceSchema"},
    )
    _str(src["deploymentId"], "source.deploymentId")
    _str(src["sourceSchema"], "source.sourceSchema")
    if not isinstance(src["stateSha256"], str) or not _HEX64.fullmatch(
        src["stateSha256"]
    ):
        raise ManifestError("source.stateSha256 must be 64 lowercase hex characters")
    if not isinstance(src["exportedAt"], str) or not _ISO_Z.fullmatch(
        src["exportedAt"]
    ):
        raise ManifestError("source.exportedAt must be ISO-8601 UTC ending in Z")
    activation = _ts(doc["activationAfter"], "activationAfter")
    if activation != boundary:
        raise ManifestError(
            "manifest activationAfter differs from the configured boundary; "
            "set the config's activationAfter to the manifest value"
        )
    acct = _keys(doc["account"], "account", {"username", "userId"})
    if acct["username"] != account["username"] or acct["userId"] != account["userId"]:
        raise ManifestError("manifest account differs from the configured account")

    if not isinstance(doc["requests"], list):
        raise ManifestError("requests must be a list")
    seen: set[tuple[int, int]] = set()
    job_ids: set[str] = set()
    by_job: dict[str, dict[str, Any]] = {}
    for i, req in enumerate(doc["requests"]):
        where = f"requests[{i}]"
        _keys(
            req,
            where,
            {
                "projectId",
                "noteableType",
                "noteableIid",
                "noteId",
                "jobId",
                "state",
                "replyNoteId",
                "topicBranch",
                "mergeRequestIid",
            },
        )
        _int(req["projectId"], f"{where}.projectId")
        _int(req["noteId"], f"{where}.noteId")
        key = (req["projectId"], req["noteId"])
        if req["noteableType"] not in NOTEABLE:
            raise ManifestError(f"{where}.noteableType must be Issue or MergeRequest")
        _int(req["noteableIid"], f"{where}.noteableIid")
        _str(req["jobId"], f"{where}.jobId", nullable=True)
        if req["state"] not in TERMINAL | OPEN:
            raise ManifestError(f"{where}.state is not a known state")
        if (req["jobId"] is None) != (req["state"] == "superseded"):
            raise ManifestError(f"{where}.jobId must be null exactly when superseded")
        if req["jobId"] is not None:
            _check_job_id(req, where, src["deploymentId"])
            job_ids.add(req["jobId"])
            by_job[req["jobId"]] = req
        _int(req["replyNoteId"], f"{where}.replyNoteId", nullable=True)
        _str(req["topicBranch"], f"{where}.topicBranch", nullable=True)
        _int(req["mergeRequestIid"], f"{where}.mergeRequestIid", nullable=True)
        if key in seen:
            raise ManifestError(f"duplicate request for project {key[0]} note {key[1]}")
        seen.add(key)

    if not isinstance(doc["pendingReplies"], list):
        raise ManifestError("pendingReplies must be a list")
    reply_keys: set[tuple[int, str, str]] = set()
    for i, rep in enumerate(doc["pendingReplies"]):
        where = f"pendingReplies[{i}]"
        _keys(
            rep, where, {"projectId", "noteableType", "noteableIid", "jobId", "marker"}
        )
        _int(rep["projectId"], f"{where}.projectId")
        if rep["noteableType"] not in NOTEABLE:
            raise ManifestError(f"{where}.noteableType must be Issue or MergeRequest")
        _int(rep["noteableIid"], f"{where}.noteableIid")
        _str(rep["jobId"], f"{where}.jobId")
        _check_dep(rep["jobId"], where, src["deploymentId"])
        _str(rep["marker"], f"{where}.marker")
        marker = _MARKER.fullmatch(rep["marker"])
        if not marker:
            raise ManifestError(
                f"{where}.marker does not match the reply marker pattern"
            )
        if marker.group(2) not in job_ids or marker.group(2) != rep["jobId"]:
            raise ManifestError(f"{where}.marker does not name the jobId of a request")
        owner = by_job[rep["jobId"]]
        if (rep["projectId"], rep["noteableType"], rep["noteableIid"]) != (
            owner["projectId"],
            owner["noteableType"],
            owner["noteableIid"],
        ):
            raise ManifestError(f"{where} does not match its request's issue or MR")
        # One job can owe several replies (an ack and a final reply), one per kind.
        rkey = (rep["projectId"], rep["jobId"], marker.group(1))
        if rkey in reply_keys:
            raise ManifestError(
                f"duplicate {marker.group(1)} pending reply for job {rep['jobId']}"
            )
        reply_keys.add(rkey)

    _publications(doc["publications"], job_ids, src["deploymentId"])

    if doc["replyMarkerPattern"] != REPLY_MARKER_PATTERN:
        raise ManifestError("replyMarkerPattern is not the canonical pattern")
    doc["_activation"] = activation
    doc["_sha256"] = hashlib.sha256(raw).hexdigest()
    return doc


def _check_dep(job_id: str, where: str, deployment: str) -> re.Match[str]:
    """A job id must parse and its ``<dep>`` part must equal source.deploymentId."""
    m = _JOB_ID.fullmatch(job_id)
    if not m:
        raise ManifestError(f"{where}.jobId is not a source job id")
    if m.group("dep") != deployment:
        raise ManifestError(f"{where}.jobId names another deployment")
    return m


def _check_job_id(req: dict[str, Any], where: str, deployment: str) -> None:
    """The job id must name this deployment and this request's project, note type, note and MR."""
    m = _check_dep(req["jobId"], where, deployment)
    is_issue = m.group("inote") is not None
    note = int(m.group("inote") or m.group("mnote"))
    if (
        int(m.group("pid")) != req["projectId"]
        or is_issue != (req["noteableType"] == "Issue")
        or note != req["noteId"]
        or (not is_issue and int(m.group("mr")) != req["noteableIid"])
    ):
        raise ManifestError(f"{where}.jobId does not match the request")


def _publications(items: Any, job_ids: set[str], deployment: str) -> None:
    """Validate the source bot's publication records. Intake never acts on them."""
    if not isinstance(items, list):
        raise ManifestError("publications must be a list")
    keys: list[tuple[str, int, str]] = []
    for i, pub in enumerate(items):
        where = f"publications[{i}]"
        _keys(pub, where, PUBLICATION_FIELDS)
        _str(pub["jobId"], f"{where}.jobId")
        _check_dep(pub["jobId"], where, deployment)
        _int(pub["projectId"], f"{where}.projectId")
        _str(pub["repository"], f"{where}.repository")
        _str(pub["topicBranch"], f"{where}.topicBranch")
        _str(pub["targetBranch"], f"{where}.targetBranch")
        _str(pub["committedSha"], f"{where}.committedSha", nullable=True)
        if type(pub["pushed"]) is not bool:
            raise ManifestError(f"{where}.pushed must be true or false")
        _int(pub["mergeRequestIid"], f"{where}.mergeRequestIid", nullable=True)
        if pub["status"] not in PUBLICATION_STATUS:
            raise ManifestError(f"{where}.status is not a known status")
        if pub["status"] == "mr-open" and (
            not pub["pushed"] or pub["mergeRequestIid"] is None
        ):
            raise ManifestError(f"{where}: mr-open needs pushed=true and an MR iid")
        if pub["jobId"] not in job_ids:
            raise ManifestError(f"{where}.jobId does not name a request")
        keys.append((pub["jobId"], pub["projectId"], pub["repository"]))
    if len({k[:2] for k in keys}) != len(keys):
        raise ManifestError("duplicate publication (jobId, projectId)")
    if keys != sorted(keys):
        raise ManifestError(
            "publications must be sorted by (jobId, projectId, repository)"
        )


def apply(store: Store, doc: dict[str, Any]) -> dict[str, int]:
    """Write a validated manifest into the state. Call under the instance lock."""
    activation: datetime = doc["_activation"]
    counts = {
        "recorded": 0,
        "unchanged": 0,
        "open": 0,
        "terminal": 0,
        "alreadyInjected": 0,
    }
    ts = now_iso()
    src = doc["source"]
    dep = src["deploymentId"]  # every row this import writes belongs to it
    exported = parse_ts(src["exportedAt"])
    with store.tx() as db:
        # Manifests of one deployment apply in export order. The same snapshot
        # again changes nothing; an older one is refused before any change.
        latest = max(
            (
                (parse_ts(r[1]), r[0])
                for r in db.execute(
                    "SELECT state_sha256, exported_at FROM handover_imports "
                    "WHERE deployment_id = ?",
                    (src["deploymentId"],),
                )
            ),
            default=None,
        )
        if latest is not None:
            if exported < latest[0]:
                raise StateError(
                    "manifest is older than the last accepted one for this deployment"
                )
            if exported == latest[0]:
                if src["stateSha256"] != latest[1]:
                    raise StateError(
                        "manifest has the exportedAt of the last accepted one "
                        "but another stateSha256"
                    )
                counts["unchanged"] = len(doc["requests"])
                counts["publications"] = len(doc["publications"])
                return counts
        stored = store.meta("activation_after")
        if stored is not None and parse_ts(stored) != activation:
            raise StateError("state already has a different activation boundary")
        account_id = store.meta("account_id")
        if account_id is not None and account_id != str(doc["account"]["userId"]):
            raise StateError("state belongs to another account")
        for req in doc["requests"]:
            key = (req["projectId"], req["noteId"])
            open_ = req["state"] in OPEN
            counts["open" if open_ else "terminal"] += 1
            blob = json.dumps(req, sort_keys=True)
            row = store.get(*key)
            if row is not None and (
                row["noteable_type"] != req["noteableType"]
                or row["noteable_iid"] != req["noteableIid"]
            ):
                raise StateError(
                    f"project {key[0]} note {key[1]} is already recorded for a "
                    "different issue or merge request"
                )
            if (
                row is not None
                and row["origin"] == "intake"
                and row["status"]
                in (
                    "intent",
                    "injected",
                    "needs-operator",
                    "dismissed",
                )
            ):
                # Intake already sent it. Keep that record, add the handover facts.
                if row["handover_json"] == blob:
                    counts["unchanged"] += 1
                    continue
                db.execute(
                    "UPDATE requests SET handover_state = ?, handover_json = ?, "
                    "handover_deployment = ?, updated_at = ? "
                    "WHERE project_id = ? AND note_id = ?",
                    (req["state"], blob, dep, ts, *key),
                )
                counts["alreadyInjected"] += 1
                continue
            status = "handover-open" if open_ else "handover-done"
            if (
                row is not None
                and row["handover_json"] == blob
                and row["status"] == status
            ):
                counts["unchanged"] += 1
                continue
            db.execute(
                "INSERT INTO requests(project_id, note_id, noteable_type, noteable_iid, "
                "origin, status, reason, job_id, handover_state, handover_json, "
                "handover_deployment, first_seen, updated_at) "
                "VALUES (?, ?, ?, ?, 'handover', ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(project_id, note_id) DO UPDATE SET origin = 'handover', "
                "status = excluded.status, reason = excluded.reason, job_id = excluded.job_id, "
                "handover_state = excluded.handover_state, "
                "handover_json = excluded.handover_json, "
                "handover_deployment = excluded.handover_deployment, "
                "updated_at = excluded.updated_at",
                (
                    *key,
                    req["noteableType"],
                    req["noteableIid"],
                    status,
                    f"source bot state {req['state']}",
                    req["jobId"],
                    req["state"],
                    blob,
                    dep,
                    ts,
                    ts,
                ),
            )
            store._unqueue(*key)
            counts["recorded"] += 1
        # Pending replies are a snapshot per deployment: the newest manifest of
        # a deployment replaces that deployment's replies, and no other's.
        db.execute("DELETE FROM pending_replies WHERE deployment_id = ?", (dep,))
        for rep in doc["pendingReplies"]:
            db.execute(
                "INSERT INTO pending_replies(project_id, noteable_type, noteable_iid, "
                "job_id, kind, marker, deployment_id) VALUES (?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(project_id, job_id, kind) "
                "DO UPDATE SET noteable_type = excluded.noteable_type, "
                "noteable_iid = excluded.noteable_iid, marker = excluded.marker, "
                "deployment_id = excluded.deployment_id",
                (
                    rep["projectId"],
                    rep["noteableType"],
                    rep["noteableIid"],
                    rep["jobId"],
                    _MARKER.fullmatch(rep["marker"]).group(1),
                    rep["marker"],
                    dep,
                ),
            )
        for pub in doc["publications"]:
            # Stored for the operator and the publisher only. Intake never acts on them.
            db.execute(
                "INSERT INTO source_publications(job_id, project_id, repository, "
                "topic_branch, target_branch, committed_sha, pushed, "
                "merge_request_iid, status, imported_at, deployment_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(job_id, project_id, repository) DO UPDATE SET "
                "topic_branch = excluded.topic_branch, "
                "target_branch = excluded.target_branch, "
                "committed_sha = excluded.committed_sha, pushed = excluded.pushed, "
                "merge_request_iid = excluded.merge_request_iid, "
                "status = excluded.status, imported_at = excluded.imported_at, "
                "deployment_id = excluded.deployment_id",
                (
                    pub["jobId"],
                    pub["projectId"],
                    pub["repository"],
                    pub["topicBranch"],
                    pub["targetBranch"],
                    pub["committedSha"],
                    int(pub["pushed"]),
                    pub["mergeRequestIid"],
                    pub["status"],
                    ts,
                    dep,
                ),
            )
        counts["publications"] = len(doc["publications"])
        if stored is None:
            store.set_meta("activation_after", activation.isoformat())
        if account_id is None:
            store.set_meta("account_id", str(doc["account"]["userId"]))
        store.set_meta("reply_marker_pattern", doc["replyMarkerPattern"])
        db.execute(
            "INSERT OR REPLACE INTO handover_imports(state_sha256, deployment_id, "
            "exported_at, source_schema, imported_at, requests) VALUES (?, ?, ?, ?, ?, ?)",
            (
                src["stateSha256"],
                src["deploymentId"],
                src["exportedAt"],
                src["sourceSchema"],
                ts,
                len(doc["requests"]),
            ),
        )
    return counts
