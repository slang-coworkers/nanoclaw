"""Check, at execution time, that a job's trigger note is unchanged and eligible.

    python3 /app/skills/khr-intake/scripts/verify_source.py --job /workspace/agent/jobs/<job>

The agent runs this as the first step of ``/khr-implement``. It reads the
fingerprint that intake staged in ``request.json``, then re-reads the note from
GitLab with GET only, through the gateway (the agent's normal read path). It
prints one line:

- ``KHR_SOURCE_OK`` (exit 0): same body hash, same author, still eligible;
- ``KHR_SOURCE_SUPERSEDED reason=<deleted|edited|author-changed|ineligible>``
  (exit 3): stop and reply that the request was superseded;
- ``KHR_SOURCE_UNVERIFIED reason=<...>`` (exit 2): the check could not run;
  stop and report ``blocked``. Never run the job unverified. A note 404 is
  ``deleted`` only when its issue or MR is readable; a 401, 403 or 404 on the
  issue or MR is ``reason=source-unavailable`` (no access is not deletion);
- ``KHR_SOURCE_REPLAY`` (exit 0): a replay job (``source`` or ``mode`` is
  exactly ``replay-dry-run``). Replay runs a past note that was selected on
  purpose, so there is no live note to check. Continue.

A live request (any other source or mode) without a fingerprint is
``KHR_SOURCE_UNVERIFIED reason=bad-request-json``: it fails closed.

Eligible means: not a system note, not written by the bot account, and not
written by a bot user. A changed body is ``edited`` even when the new text is
also a valid request: each new comment is a new job, an edit never is.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, TextIO

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gitlab_read import GitLabError, ReadOnlyError, ReadOnlyGitLab

REPLAY = "replay-dry-run"


class SourceUnavailable(Exception):
    """The issue or MR cannot be read: no access, which is not deletion."""

    def __init__(self, status: int | None):
        super().__init__(f"source unavailable (HTTP {status})")
        self.status = status


def _fail(out: TextIO, tag: str, reason: str, code: int) -> int:
    print(f"{tag} reason={reason}", file=out)
    return code


def verify(fp: dict[str, Any], gl: ReadOnlyGitLab) -> str | None:
    """Return None when the note is unchanged and eligible, else the reason."""
    path = str(fp["note_api_path"])
    try:
        note = gl.get(path)
    except GitLabError as exc:
        if exc.status != 404:
            raise
        # GitLab answers 404 for "no access" too. Only a readable issue or
        # MR proves that the note was deleted; otherwise the check cannot run.
        parent, sep, _ = path.rpartition("/notes/")
        if not sep:
            raise
        try:
            gl.get(parent)
        except GitLabError as inner:
            if inner.status in (401, 403, 404):
                raise SourceUnavailable(inner.status) from None
            raise
        return "deleted"
    if not isinstance(note, dict):
        return "deleted"
    body = note.get("body") or ""
    if hashlib.sha256(body.encode("utf-8")).hexdigest() != fp["body_sha256"]:
        return "edited"
    author_id = (note.get("author") or {}).get("id")
    if author_id != fp["author_id"]:
        return "author-changed"
    if note.get("system") or author_id == fp["account"]["userId"]:
        return "ineligible"
    user = gl.get(f"/api/v4/users/{author_id}")
    if not isinstance(user, dict) or user.get("id") != author_id or user.get("bot"):
        return "ineligible"
    return None


def main(
    argv: list[str] | None = None, out: TextIO = sys.stdout, transport=None
) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--job", required=True, help="the job directory")
    args = ap.parse_args(argv)
    try:
        request = json.loads((Path(args.job) / "request.json").read_text("utf-8"))
        if isinstance(request, dict) and REPLAY in (
            request.get("source"),
            request.get("mode"),
        ):
            print("KHR_SOURCE_REPLAY", file=out)
            return 0
        fp = request["fingerprint"]
        gl = ReadOnlyGitLab(str(fp["gitlab_url"]), transport=transport)
        gl.set_budget(4)
        reason = verify(fp, gl)
    except SourceUnavailable:
        return _fail(out, "KHR_SOURCE_UNVERIFIED", "source-unavailable", 2)
    except (OSError, ValueError, KeyError, TypeError):
        return _fail(out, "KHR_SOURCE_UNVERIFIED", "bad-request-json", 2)
    except (GitLabError, ReadOnlyError) as exc:
        status = getattr(exc, "status", None)
        return _fail(out, "KHR_SOURCE_UNVERIFIED", f"gitlab-{status or 'error'}", 2)
    if reason:
        return _fail(out, "KHR_SOURCE_SUPERSEDED", reason, 3)
    print("KHR_SOURCE_OK", file=out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
