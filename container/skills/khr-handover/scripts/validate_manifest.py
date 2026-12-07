"""Strict validator for the khr handover manifest (schema ``khr-handover/1``).

    python3 validate_manifest.py MANIFEST.json

Import it as a module and call ``validate(obj)``. It returns a list of problems.
An empty list means the manifest is valid. The CLI prints one problem per line
and exits 0 when the list is empty, 1 when it is not, and 2 when the file
cannot be read as JSON.

The checks:

- exact key sets at every level, with no extra or missing keys;
- types and ranges: ids are positive integers (never booleans), enums are
  exact, and nullable fields are null or the stated type;
- ``stateSha256`` is 64 lowercase hex characters, ``exportedAt`` is UTC with a
  trailing ``Z``, and ``activationAfter`` carries a time zone;
- ``replyMarkerPattern`` equals ``REPLY_MARKER_PATTERN`` exactly, whether or
  not there are pending replies;
- ``requests`` are sorted by (projectId, noteId) with no duplicate, and no job
  id appears twice. ``jobId`` is null exactly when the state is
  ``superseded``. Otherwise it parses as a source job id whose deployment,
  project, note type, note id and (for an MR) iid match the request and
  ``source.deploymentId``;
- ``pendingReplies`` are sorted by (projectId, jobId), and each one names a
  request with the same project, noteable type and noteable iid. Each marker
  matches the pattern in full, and group 2 equals its ``jobId``;
- ``publications`` are sorted by (jobId, projectId, repository) with at most
  one per (jobId, projectId). Each names a request. ``status`` agrees with
  ``pushed`` and ``mergeRequestIid`` (``mr-open`` needs both). Each request's
  ``topicBranch`` and ``mergeRequestIid`` equal its trigger-project
  publication, or are null when it has none.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from typing import Any

SCHEMA = "khr-handover/1"
STATES = (
    "done",
    "failed",
    "rejected",
    "superseded",
    "queued",
    "running",
    "publish-pending",
)
NOTEABLE_TYPES = ("Issue", "MergeRequest")

TOP_KEYS = {
    "schema",
    "source",
    "activationAfter",
    "account",
    "requests",
    "pendingReplies",
    "publications",
    "replyMarkerPattern",
}
SOURCE_KEYS = {"deploymentId", "stateSha256", "exportedAt", "sourceSchema"}
ACCOUNT_KEYS = {"username", "userId"}
REQUEST_KEYS = {
    "projectId",
    "noteableType",
    "noteableIid",
    "noteId",
    "jobId",
    "state",
    "replyNoteId",
    "topicBranch",
    "mergeRequestIid",
}
PENDING_KEYS = {"projectId", "noteableType", "noteableIid", "jobId", "marker"}
PUBLICATION_KEYS = {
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
PUBLICATION_STATUSES = ("pushed", "mr-open", "unpushed", "failed")
OBJECT_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")

# Source job ids, shared with the exporter. Two forms:
#   <deployment>:p<project>:issue-note:<note>
#   <deployment>:p<project>:merge-request-discussion-note:<mr iid>:<discussion>:<note>
DEPLOYMENT = r"[A-Za-z0-9._-]+"
JOB_ID = (
    rf"{DEPLOYMENT}:p[0-9]+:(?:issue-note:[0-9]+"
    r"|merge-request-discussion-note:[0-9]+:[0-9a-f]+:[0-9]+)"
)
ISSUE_JOB_ID = re.compile(rf"({DEPLOYMENT}):p([0-9]+):issue-note:([0-9]+)")
MR_JOB_ID = re.compile(
    rf"({DEPLOYMENT}):p([0-9]+):merge-request-discussion-note:"
    r"([0-9]+):([0-9a-f]+):([0-9]+)"
)
# The source ends every reply and status note with
# "<!-- khrbot:<kind>:<job id> -->". Group 1 is the kind, group 2 the job id.
# No named groups, so it also works in JavaScript. A manifest must carry
# exactly this pattern.
REPLY_MARKER_PATTERN = (
    rf"<!-- khrbot:(ack|complete|failed|rejected|partial):({JOB_ID}) -->"
)


def parse_job_id(job_id: str) -> dict[str, Any] | None:
    """Split a source job id, or return None when it has neither form."""
    m = ISSUE_JOB_ID.fullmatch(job_id)
    if m:
        return {
            "deploymentId": m[1],
            "projectId": int(m[2]),
            "noteableType": "Issue",
            "noteableIid": None,
            "noteId": int(m[3]),
            "discussionId": None,
        }
    m = MR_JOB_ID.fullmatch(job_id)
    if m:
        return {
            "deploymentId": m[1],
            "projectId": int(m[2]),
            "noteableType": "MergeRequest",
            "noteableIid": int(m[3]),
            "noteId": int(m[5]),
            "discussionId": m[4],
        }
    return None


SAFE_ID = re.compile(r"[A-Za-z0-9._-]+")
SHA256 = re.compile(r"[0-9a-f]{64}")
UTC_Z = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z")
USERNAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")


def _pos_int(value: Any) -> bool:
    return type(value) is int and value > 0


def _keys(obj: Any, expected: set[str], where: str, out: list[str]) -> bool:
    if not isinstance(obj, dict):
        out.append(f"{where}: must be an object")
        return False
    missing = sorted(expected - obj.keys())
    extra = sorted(obj.keys() - expected)
    if missing:
        out.append(f"{where}: missing keys {missing}")
    if extra:
        out.append(f"{where}: unknown keys {extra}")
    return not missing


def _aware_time(value: Any) -> datetime | None:
    if not isinstance(value, str) or "T" not in value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def _check_source(source: Any, out: list[str]) -> None:
    if not _keys(source, SOURCE_KEYS, "source", out):
        return
    deployment = source["deploymentId"]
    if not isinstance(deployment, str) or not SAFE_ID.fullmatch(deployment):
        out.append("source.deploymentId: must match [A-Za-z0-9._-]+")
    sha = source["stateSha256"]
    if not isinstance(sha, str) or not SHA256.fullmatch(sha):
        out.append("source.stateSha256: must be 64 lowercase hex characters")
    exported = source["exportedAt"]
    if (
        not isinstance(exported, str)
        or not UTC_Z.fullmatch(exported)
        or _aware_time(exported) is None
    ):
        out.append("source.exportedAt: must be an ISO-8601 UTC time ending in Z")
    schema = source["sourceSchema"]
    if not isinstance(schema, str) or not schema.strip():
        out.append("source.sourceSchema: must be a non-empty string")


def _check_account(account: Any, out: list[str]) -> None:
    if not _keys(account, ACCOUNT_KEYS, "account", out):
        return
    username = account["username"]
    if not isinstance(username, str) or not USERNAME.fullmatch(username):
        out.append("account.username: must be a GitLab username")
    if not _pos_int(account["userId"]):
        out.append("account.userId: must be a positive integer")


def _check_job_identity(
    where: str, job: str, req: dict[str, Any], deployment: str | None, out: list[str]
) -> bool:
    parsed = parse_job_id(job)
    if parsed is None:
        out.append(f"{where}.jobId: does not have a source job id form")
        return False
    good = True
    if deployment is not None and parsed["deploymentId"] != deployment:
        out.append(f"{where}.jobId: deployment differs from source.deploymentId")
        good = False
    for key in ("projectId", "noteableType", "noteId"):
        if parsed[key] != req[key]:
            out.append(f"{where}.jobId: {key} differs from the request")
            good = False
    if (
        parsed["noteableIid"] is not None
        and parsed["noteableIid"] != req["noteableIid"]
    ):
        out.append(f"{where}.jobId: MR iid differs from the request")
        good = False
    return good


def _check_request(
    index: int, req: Any, deployment: str | None, out: list[str]
) -> bool:
    where = f"requests[{index}]"
    if not _keys(req, REQUEST_KEYS, where, out):
        return False
    ok = True
    for key in ("projectId", "noteableIid", "noteId"):
        if not _pos_int(req[key]):
            out.append(f"{where}.{key}: must be a positive integer")
            ok = False
    for key in ("replyNoteId", "mergeRequestIid"):
        if req[key] is not None and not _pos_int(req[key]):
            out.append(f"{where}.{key}: must be null or a positive integer")
    if req["noteableType"] not in NOTEABLE_TYPES:
        out.append(f"{where}.noteableType: must be one of {list(NOTEABLE_TYPES)}")
        ok = False
    if req["state"] not in STATES:
        out.append(f"{where}.state: must be one of {list(STATES)}")
    job = req["jobId"]
    if req["state"] == "superseded":
        if job is not None:
            out.append(f"{where}.jobId: must be null for a superseded request")
    elif not isinstance(job, str) or not job:
        out.append(f"{where}.jobId: must be a non-empty string unless superseded")
        ok = False
    elif ok:
        ok = _check_job_identity(where, job, req, deployment, out)
    branch = req["topicBranch"]
    if branch is not None and (not isinstance(branch, str) or not branch):
        out.append(f"{where}.topicBranch: must be null or a non-empty string")
    return ok


def _check_pending(
    index: int, item: Any, pattern: re.Pattern[str] | None, out: list[str]
) -> bool:
    where = f"pendingReplies[{index}]"
    if not _keys(item, PENDING_KEYS, where, out):
        return False
    ok = True
    for key in ("projectId", "noteableIid"):
        if not _pos_int(item[key]):
            out.append(f"{where}.{key}: must be a positive integer")
            ok = False
    if item["noteableType"] not in NOTEABLE_TYPES:
        out.append(f"{where}.noteableType: must be one of {list(NOTEABLE_TYPES)}")
        ok = False
    job = item["jobId"]
    if not isinstance(job, str) or not job:
        out.append(f"{where}.jobId: must be a non-empty string")
        ok = False
    marker = item["marker"]
    if not isinstance(marker, str) or not marker:
        out.append(f"{where}.marker: must be a non-empty string")
        return False
    if pattern is not None:
        match = pattern.fullmatch(marker)
        if match is None:
            out.append(f"{where}.marker: does not match replyMarkerPattern")
        elif match.re.groups < 2 or match.group(2) != job:
            out.append(f"{where}.marker: job id in the marker differs from jobId")
    return ok


def _check_publication(index: int, pub: Any, out: list[str]) -> bool:
    where = f"publications[{index}]"
    if not _keys(pub, PUBLICATION_KEYS, where, out):
        return False
    ok = True
    if not isinstance(pub["jobId"], str) or not pub["jobId"]:
        out.append(f"{where}.jobId: must be a non-empty string")
        ok = False
    if not _pos_int(pub["projectId"]):
        out.append(f"{where}.projectId: must be a positive integer")
        ok = False
    for key in ("repository", "topicBranch", "targetBranch"):
        if not isinstance(pub[key], str) or not pub[key]:
            out.append(f"{where}.{key}: must be a non-empty string")
            ok = False
    sha = pub["committedSha"]
    if sha is not None and (not isinstance(sha, str) or not OBJECT_ID.fullmatch(sha)):
        out.append(f"{where}.committedSha: must be null or a hex object id")
    if type(pub["pushed"]) is not bool:
        out.append(f"{where}.pushed: must be a boolean")
    mr = pub["mergeRequestIid"]
    if mr is not None and not _pos_int(mr):
        out.append(f"{where}.mergeRequestIid: must be null or a positive integer")
    status = pub["status"]
    if status not in PUBLICATION_STATUSES:
        out.append(f"{where}.status: must be one of {list(PUBLICATION_STATUSES)}")
    elif status == "mr-open" and (mr is None or pub["pushed"] is not True):
        out.append(f"{where}.status: mr-open needs a mergeRequestIid and pushed=true")
    elif status == "pushed" and (pub["pushed"] is not True or mr is not None):
        out.append(f"{where}.status: pushed needs pushed=true and no MR")
    elif status == "unpushed" and (pub["pushed"] is not False or mr is not None):
        out.append(f"{where}.status: unpushed needs pushed=false and no MR")
    return ok


def validate(obj: Any) -> list[str]:
    """Return every contract violation in ``obj``. An empty list means valid."""
    out: list[str] = []
    if not _keys(obj, TOP_KEYS, "manifest", out):
        return out
    if obj["schema"] != SCHEMA:
        out.append(f"schema: must be {SCHEMA!r}")
    _check_source(obj["source"], out)
    source = obj["source"]
    deployment = (
        source["deploymentId"]
        if isinstance(source, dict) and isinstance(source.get("deploymentId"), str)
        else None
    )
    if _aware_time(obj["activationAfter"]) is None:
        out.append("activationAfter: must be an ISO-8601 time with a time zone")
    _check_account(obj["account"], out)

    if obj["replyMarkerPattern"] != REPLY_MARKER_PATTERN:
        out.append("replyMarkerPattern: must equal the source marker pattern exactly")
    pattern = re.compile(REPLY_MARKER_PATTERN)

    requests = obj["requests"]
    by_job: dict[str, tuple[int, str, int]] = {}
    request_pub: dict[str, tuple[Any, Any]] = {}
    if not isinstance(requests, list):
        out.append("requests: must be a list")
        requests = []
    previous: tuple[int, int] | None = None
    seen_notes: set[tuple[int, int]] = set()
    for index, req in enumerate(requests):
        if not _check_request(index, req, deployment, out):
            continue
        key = (req["projectId"], req["noteId"])
        if key in seen_notes:
            out.append(f"requests[{index}]: duplicate (projectId, noteId) {key}")
        seen_notes.add(key)
        if previous is not None and key < previous:
            out.append(f"requests[{index}]: not sorted by (projectId, noteId)")
        previous = key
        job = req["jobId"]
        if isinstance(job, str) and job:
            if job in by_job:
                out.append(f"requests[{index}]: duplicate jobId")
            by_job[job] = (req["projectId"], req["noteableType"], req["noteableIid"])
            request_pub[job] = (req["topicBranch"], req["mergeRequestIid"])

    pending = obj["pendingReplies"]
    if not isinstance(pending, list):
        out.append("pendingReplies: must be a list")
        pending = []
    previous_pending: tuple[int, str] | None = None
    seen_pending: set[tuple[int, str, str]] = set()
    for index, item in enumerate(pending):
        if not _check_pending(index, item, pattern, out):
            continue
        key = (item["projectId"], item["jobId"])
        if previous_pending is not None and key < previous_pending:
            out.append(f"pendingReplies[{index}]: not sorted by (projectId, jobId)")
        previous_pending = key
        full = (item["projectId"], item["jobId"], item["marker"])
        if full in seen_pending:
            out.append(f"pendingReplies[{index}]: duplicate entry")
        seen_pending.add(full)
        target = by_job.get(item["jobId"])
        if target is None:
            out.append(f"pendingReplies[{index}]: jobId has no request")
        elif target != (item["projectId"], item["noteableType"], item["noteableIid"]):
            out.append(f"pendingReplies[{index}]: target differs from its request")

    pubs = obj["publications"]
    if not isinstance(pubs, list):
        out.append("publications: must be a list")
        pubs = []
    previous_pub: tuple[str, int, str] | None = None
    seen_pubs: set[tuple[str, int]] = set()
    trigger_pub: dict[str, tuple[Any, Any]] = {}
    for index, pub in enumerate(pubs):
        if not _check_publication(index, pub, out):
            continue
        key = (pub["jobId"], pub["projectId"], pub["repository"])
        if key[:2] in seen_pubs:
            out.append(f"publications[{index}]: duplicate (jobId, projectId)")
        seen_pubs.add(key[:2])
        if previous_pub is not None and key < previous_pub:
            out.append(
                f"publications[{index}]: not sorted by (jobId, projectId, repository)"
            )
        previous_pub = key
        target = by_job.get(pub["jobId"])
        if target is None:
            out.append(f"publications[{index}]: jobId has no request")
        elif target[0] == pub["projectId"]:
            trigger_pub[pub["jobId"]] = (pub["topicBranch"], pub["mergeRequestIid"])
    for job, fields in request_pub.items():
        if fields != trigger_pub.get(job, (None, None)):
            out.append(
                f"request {job!r}: topicBranch and mergeRequestIid differ from its "
                "trigger-project publication"
            )
    return out


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: validate_manifest.py MANIFEST.json", file=sys.stderr)
        return 2
    try:
        with open(args[0], encoding="utf-8") as fh:
            obj = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"cannot read manifest: {exc}", file=sys.stderr)
        return 2
    problems = validate(obj)
    for problem in problems:
        print(problem)
    if not problems:
        print("valid")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
