"""Package a finished khr job for khr-publisher: one deterministic tar plus its SHA-256.

    python3 package_job.py --job /workspace/agent/jobs/<job> [--reply]

Without ``--reply``, only a ``complete`` outcome is packaged. Anything else
prints ``KHR_PACKAGE_SKIPPED`` and exits 3: there is nothing to publish.

With ``--reply``, only an outcome that ends without a publish is packaged
(``rejected``, ``blocked``, ``no-change``, ``complete-with-incidents``): the same
members without bundles, as ``result/reply-<job>.tar``, printed as
``KHR_REPLY_PACKAGE: path=... sha256=...``. khr-publisher posts its note once
(``publish.py reply``).

The tar (``result/publish-<job>.tar``) holds exactly:

- ``outcome.json``, as ``finish_job.py`` wrote it;
- ``request.json``: only the note target (``project_id``, ``kind``, ``iid``) and
  the trigger note id (``note_id``) when the request has one, so the publisher
  can mark that request's to-do done, and for an MR request its discussion
  (``discussion_id``), so every reply goes into that discussion;
- ``note.md``: the publish-form reply ``finish_job.py`` rendered;
- ``<repository>.bundle`` for each changed repository.

Members are sorted, with fixed mtime, owner and mode, so the same job always
yields the same bytes. The publisher re-derives and checks everything in it; the
hash only ties the tar to the message that announced it.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import tarfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from khrjob import JobError, read_json


def _member(name: str, data: bytes) -> tuple[tarfile.TarInfo, io.BytesIO]:
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mtime = 0
    info.mode = 0o644
    info.uid = info.gid = 0
    info.uname = info.gname = ""
    return info, io.BytesIO(data)


REPLY_STATUSES = ("rejected", "blocked", "no-change", "complete-with-incidents")


def package(job_root: Path, reply: bool = False) -> tuple[Path, str]:
    outcome = read_json(job_root / "outcome.json")
    status = outcome.get("status")
    if reply and status not in REPLY_STATUSES:
        raise LookupError(f"outcome status is {status!r}, not a reply status")
    if not reply and status != "complete":
        raise LookupError(f"outcome status is {status!r}, not complete")
    request = read_json(job_root / "request.json")
    result = job_root / "result"
    members: dict[str, bytes] = {
        "outcome.json": (job_root / "outcome.json").read_bytes(),
        "request.json": (
            json.dumps(
                {
                    k: request[k]
                    for k in ("project_id", "kind", "iid", "note_id", "discussion_id")
                    if k in request
                    and not (k == "discussion_id" and request["kind"] != "mr")
                },
                sort_keys=True,
            )
            + "\n"
        ).encode(),
        "note.md": (result / "note.md").read_bytes(),
    }
    for repo in [] if reply else outcome["repositories"]:
        if repo["changed"]:
            bundle = result / f"{repo['name']}.bundle"
            if not bundle.is_file():
                raise JobError(f"missing bundle for {repo['name']}")
            members[bundle.name] = bundle.read_bytes()
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        for name in sorted(members):
            tar.addfile(*_member(name, members[name]))
    data = buf.getvalue()
    out = result / f"{'reply' if reply else 'publish'}-{job_root.name}.tar"
    out.write_bytes(data)
    return out, hashlib.sha256(data).hexdigest()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--job", required=True)
    ap.add_argument("--reply", action="store_true")
    args = ap.parse_args(argv)
    try:
        path, digest = package(Path(args.job).resolve(), args.reply)
    except LookupError as exc:
        print(f"KHR_PACKAGE_SKIPPED: {exc}")
        return 3
    except (JobError, OSError, KeyError) as exc:
        print(f"KHR_PACKAGE_FAILED: {exc}")
        return 2
    label = "KHR_REPLY_PACKAGE" if args.reply else "KHR_PACKAGE"
    print(f"{label}: path={path} sha256={digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
