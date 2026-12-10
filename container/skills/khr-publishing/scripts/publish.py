"""Verify a khrbotnv publish package and publish it: leased fast-forward push, Draft MR, one note.

    python3 publish.py run --package <tar> --sha256 <hex> [--execute]
    python3 publish.py reply --package <tar> --sha256 <hex> [--execute]

``run`` publishes a ``complete`` job. ``reply`` posts the finish note of a job
that ended without a publish (``rejected``, ``blocked``, ``no-change``,
``complete-with-incidents``): a package with no bundles, the same checks on the
note, its target and the STE rules, one note with a marker, never repeated.
After either, the request's own to-do is marked done (one to-do, by id).

One process, under one exclusive lock, does everything, so nothing can change
between the checks and the writes. The manifest is the fixed install file
(``/workspace/agent/khr-manifest.json``); there is no override. Without
``--execute`` it stops after writing ``verified.json`` and ``plan.json``.
Publishing also needs ``"publishEnabled": true`` in the manifest; otherwise the
result is ``verified`` with the reason, and nothing is written. That is the
in-process second check. The publish switch itself is the gateway: the write
key attached to this agent and the stage C rules of
``container/spines/khr/gateway-rules.md``.

These switches and checks stop a bad *package*. They are not the boundary
against a misbehaving publisher agent: that is the gateway, which holds the only
write key and allows only the endpoints in ``container/spines/khr/gateway-rules.md``.

Every GitLab call and every push also goes through ``WriteGuard``: the static
allowlist of ``write_policy.py`` (no PATCH or DELETE, a PUT only to edit a
status note, never an approve or merge endpoint), bound to the verified plan
(exact project, note target, URL, branch and head) with a per-run write budget. Verification gets a guard with no
write allowance at all.

Verification trusts nothing in the package:

- the tar is read once (size-capped), its SHA-256 matches the announcing message,
  and the same bytes are extracted into a fresh directory: only the known members
  (``outcome.json``, ``request.json``, ``note.md``, ``<repo>.bundle``), plain
  regular non-sparse files, bounded in count and size;
- the outcome is ``complete`` with no incidents or problems, for well-formed job,
  change set and repositories (no duplicates);
- the note as posted (``safe_note(note.md)``) matches the exact grammar that
  ``finish_job.render_reply`` emits, with the source bot's first line for this
  request and status (``khrjob.reply_header``), its prose passes the khr STE allowlist and
  the ASD-STE100 checker of the ``khr-ste-writing`` skill, and so does the
  outcome's summary line (``draftTitle``; the khrjob adapter, as in
  ``finish_job.py``; a local check, before any GitLab call; a missing checker
  refuses the package);
- the job branch is the source bot's name for the request,
  ``codex/khrbot-<deployment>-<short id>-<digest>`` (``khrjob.topic_branch``),
  the same in every repository; a new MR is titled ``Draft: khrbot: <title>``
  with the request's issue or MR title, read from GitLab (``mr_title``);
- every changed repository is in the manifest and the job's project scope, with
  that branch and the manifest's target-branch policy; both projects are
  private on GitLab, and the request's trigger note is on its issue or MR;
- the project is fetched read-only. The bundle names exactly the topic at the
  outcome head. The base is on the remote target, or is a head this publisher
  pushed for that topic. A remote topic must be one this publisher pushed, and the
  head must descend from it (a fast-forward);
- the commits between base and head are exactly the outcome's, none is a merge,
  every author and committer is the manifest identity, and every full commit
  message, read from the quarantined objects, passes the same STE check;
- the note goes where the request was made, a person's MR too (the source bot
  replied there); a person's MR is never continued and its branch never pushed;
- a repository marked ``continues`` adds commits to the existing source branch
  of an MR of the request's change set, as the source bot did ("it will only
  add commits to an MR that it owns"): the MR the request was made on when the
  bot account owns it, or an MR that the change-set record
  (``change_set_records``: the source bot's handover publications and this
  publisher's MRs) puts in the request's thread or, for an MR request, on that
  MR's branch. Each is read again on GitLab (``check_owned_mr``). The bundle
  names the job's branch; the push goes to the MR's branch, leased on its
  verified tip, and is a fast-forward of commits by the manifest identity only.
  A continued MR is never created, retitled, marked ready or draft, merged or
  approved.

Execution, in order, each step journaled (intent first, fsynced) in
``publish-log.jsonl``:

1. a publication already completed (same job, target and heads) returns its
   recorded result and writes nothing;
2. MR preflight before any write: every MR from the topic branch must be this
   publisher's own open Draft MR for the same target, created (or attempted) by
   this publisher; a closed or merged one is never replaced. Each continued MR
   is read again and must still pass ``check_owned_mr`` at the verified head;
3. ``git push --force-with-lease=<topic>:<verified tip or absent>`` of the head,
   so the server rejects the update if the topic moved since verification; the
   head was already proven to fast-forward that tip;
4. reuse the Draft MR or create it (a continued MR is only linked);
5. post ``note.md`` (GitLab quick-action lines escaped) plus the MR links, the
   publication's own key (``<!-- khr-publish:<key> -->``) and the source bot's
   trailing marker ``<!-- khrbot:<kind>:<source key> -->``.

One terminal reply per request, from either bot: before any write, the thread
is read for a note by this account that ends with a ``complete``, ``failed`` or
``rejected`` marker for the request's source key. The source bot posted as the
same account with the same marker, so its reply counts as the answer. A
publication then writes nothing (refused), and a reply is not posted again.
Only a note this publication journaled the intent for, or that carries its own
key just before the marker, is its own retry.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

sys.path.insert(
    0, str(Path(__file__).resolve().parents[2] / "khr-job-prep" / "scripts")
)
sys.path.insert(
    0, str(Path(__file__).resolve().parents[2] / "khr-handover" / "scripts")
)

import validate_manifest
from khrjob import (
    BRANCH,
    REPLY_KIND,
    STE_SHOWN,
    TERMINAL_KINDS,
    JobError,
    SteCheck,
    change_set_threads,
    commit_message_findings,
    deployment_id,
    git_env,
    load_ste_checker,
    note_findings,
    now_iso,
    read_json,
    reply_header,
    reply_marker,
    source_key,
    ste_title_findings,
    topic_branch,
    write_json,
)
from write_policy import (
    ACK_EMOJI,
    CONTINUED_REF,
    MAX_WRITES_PER_RUN,
    MR_TITLE_PREFIX,
    NEVER_CONTINUED,
    WriteRefused,
    check_api,
    check_push,
)

DEFAULT_MANIFEST = "/workspace/agent/khr-manifest.json"
DEFAULT_ROOT = "/workspace/agent/publish"
MAX_TOTAL = 512 * 1024 * 1024
MAX_MEMBERS = 32
MAX_SMALL = {"outcome.json": 4 << 20, "request.json": 4096, "note.md": 64 << 10}
MAX_PAGES = 5
READ_TIMEOUT = 60
# A write may be held at the gateway for a human approval (gateway-rules.md, stages C1 and C2).
WRITE_TIMEOUT = 900
_BUNDLE = re.compile(r"^[A-Za-z0-9._-]{1,128}\.bundle$")
_JOB = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
_SHA = re.compile(r"^[0-9a-f]{40}$")
_BRANCH = re.compile(r"^(?!-)(?!.*\.\.)(?!.*//)[A-Za-z0-9._/-]{1,200}(?<![/.])$")
_CHANGE_SET = re.compile(r"^p[0-9]+:(issue|mr):[0-9]+$")
_PROJECT_PATH = re.compile(r"^[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)+$")
# A GitLab quick action is a line starting with "/" (leading blanks allowed).
_QUICK_ACTION = re.compile(r"^[\s\u00a0\u1680\u2000-\u200b\u202f\u205f\u3000\ufeff]*/")


class PublishError(Exception):
    pass


class RetryablePublishError(PublishError):
    """A GitLab call that may pass later: 429, a 5xx, or GitLab unreachable."""


class ConflictPublishError(PublishError):
    """A GitLab write answered 409, such as an award emoji that is already there."""


# --- GitLab REST (credentials are injected by the gateway, never held here) ---

Api = Callable[[str, str, dict[str, Any] | None], Any]


def gitlab_api(base_url: str) -> Api:
    root = base_url.rstrip("/") + "/api/v4"

    def call(method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(root + path, data=data, method=method)
        req.add_header("Accept", "application/json")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            timeout = READ_TIMEOUT if method == "GET" else WRITE_TIMEOUT
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.geturl().split("?")[0] != (root + path).split("?")[0]:
                    raise PublishError(f"GitLab {method} was redirected")
                return json.loads(resp.read() or b"null")
        except urllib.error.HTTPError as exc:
            retry = exc.code == 429 or exc.code >= 500
            error = (
                RetryablePublishError
                if retry
                else ConflictPublishError
                if exc.code == 409
                else PublishError
            )
            raise error(f"GitLab {method} {path.split('?')[0]} -> {exc.code}") from exc
        except urllib.error.URLError as exc:
            raise RetryablePublishError(
                f"GitLab {method} unreachable: {exc.reason}"
            ) from exc

    return call


def _project(path_or_id: str | int) -> str:
    return "/projects/" + urllib.parse.quote(str(path_or_id), safe="")


class WriteGuard:
    """Every GitLab call and push of one run, checked before it leaves the process.

    The static shape comes from ``write_policy`` (the same allowlist as the
    gateway's ``khr-publisher`` rules). On top of it, each write must be one the
    verified plan names, and each is allowed once:

    - a note: only the plan's note target, at most one;
    - an MR: only ``POST`` on a plan project, from a plan topic to its target,
      with the plan's title, at most one per plan MR;
    - a push: only the plan's URL, topic and head, at most once each;
    - a to-do: only an id passed to ``allow_todo`` (the request's own to-do,
      found by its note), once;
    - an award emoji: only the note passed to ``allow_award`` (the request's own
      note), once;
    - a note edit: only the path passed to ``allow_edit`` (a status note that
      ``status_note.py`` read back first), once.

    Any other write kind is refused. ``WriteGuard(api)`` with no plan allows
    reads only.
    """

    def __init__(self, api: Api, p: dict[str, Any] | None = None) -> None:
        self._api = api
        self._writes = 0
        self._mrs: list[dict[str, Any]] = []
        self._notes: list[str] = []
        self._pushes: list[tuple[str, str, str]] = []
        self._todos: list[str] = []
        self._awards: list[str] = []
        self._edits: list[str] = []
        if p is not None:
            self._mrs = [
                {
                    "path": f"{_project(mr['projectId'])}/merge_requests",
                    "source_branch": mr["sourceBranch"],
                    "target_branch": mr["targetBranch"],
                    "title": mr["title"],
                }
                for mr in p["mergeRequests"]
            ]
            self._notes = [notes_path(p["note"])]
            self._pushes = [
                (push["url"], f"refs/heads/{push['topicBranch']}", push["head"])
                for push in p["pushes"]
            ]

    def allow_todo(self, todo_id: int) -> None:
        """Allow one ``mark_as_done`` of this to-do id."""
        if not isinstance(todo_id, int) or isinstance(todo_id, bool) or todo_id <= 0:
            raise PublishError("write guard: a to-do id must be a positive integer")
        self._todos.append(f"/todos/{todo_id}/mark_as_done")

    def allow_award(self, note: dict[str, Any]) -> str:
        """Allow one award emoji on the request's own note; returns its path."""
        ids = (note.get("projectId"), note.get("iid"), note.get("noteId"))
        if note.get("kind") not in ("issue", "mr") or not all(map(_positive, ids)):
            raise PublishError("write guard: an award needs the request's own note")
        path = award_path(note)
        self._awards.append(path)
        return path

    def allow_edit(self, path: str) -> None:
        """Allow one edit of this note (``PUT .../notes/<id>``, checked by write_policy)."""
        self._edits.append(path)

    def _spend(self) -> None:
        self._writes += 1
        if self._writes > MAX_WRITES_PER_RUN:
            raise PublishError("the per-run write budget is spent")

    def __call__(
        self, method: str, path: str, body: dict[str, Any] | None = None
    ) -> Any:
        try:
            kind = check_api(method, path, body)
        except WriteRefused as exc:
            raise PublishError(f"write guard: {exc}") from exc
        if kind == "note":
            if path not in self._notes:
                raise PublishError(f"write guard: no planned note for {path}")
            self._notes.remove(path)
        elif kind == "mr":
            want = {**(body or {}), "path": path}
            match = [m for m in self._mrs if all(m[k] == want.get(k) for k in m)]
            if not match:
                raise PublishError(f"write guard: no planned MR for {path}")
            self._mrs.remove(match[0])
        elif kind == "todo":
            if path not in self._todos:
                raise PublishError(f"write guard: no allowed to-do for {path}")
            self._todos.remove(path)
        elif kind == "award":
            if path not in self._awards:
                raise PublishError(f"write guard: no allowed award for {path}")
            self._awards.remove(path)
        elif kind == "edit":
            if path not in self._edits:
                raise PublishError(f"write guard: no allowed edit of {path}")
            self._edits.remove(path)
        elif kind is not None:
            raise PublishError(f"write guard: unknown write kind {kind!r}")
        if kind is not None:
            self._spend()
        return self._api(method, path, body)

    def push(self, url: str, refspec: str, lease: str) -> None:
        """Check one push before it runs; raises PublishError."""
        try:
            check_push(refspec, lease)
        except WriteRefused as exc:
            raise PublishError(f"write guard: {exc}") from exc
        head, _, ref = refspec.partition(":")
        if (url, ref, head) not in self._pushes:
            raise PublishError(f"write guard: no planned push of {ref}")
        self._pushes.remove((url, ref, head))
        self._spend()


# --- git, always with the hardened job environment -----------------------------


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        env=git_env(),
        check=False,
    )
    if check and result.returncode != 0:
        # push --porcelain reports the per-ref reason (e.g. "stale info") on stdout.
        detail = " ".join((result.stderr.strip(), result.stdout.strip()[-200:]))
        raise PublishError(f"git {' '.join(args[:2])} failed: {detail[:400]}")
    return result


def _remote_heads(cache: Path, url: str, *branches: str) -> dict[str, str]:
    out = _git(
        cache,
        "ls-remote",
        "--upload-pack=git-upload-pack",
        "--",
        url,
        *[f"refs/heads/{b}" for b in branches],
    ).stdout
    heads = {}
    for line in out.splitlines():
        sha, ref = line.split("\t", 1)
        heads[ref.removeprefix("refs/heads/")] = sha
    return heads


def _is_ancestor(cache: Path, a: str, b: str) -> bool:
    return _git(cache, "merge-base", "--is-ancestor", a, b, check=False).returncode == 0


def clone_url(manifest: dict[str, Any], repo: dict[str, Any]) -> str:
    """The project's Git URL, always derived from the manifest's GitLab and path.

    ``cloneUrl`` is accepted only as a local ``file://`` repository (tests and
    offline mirrors), never as a different host or a Git option.
    """
    base = str(manifest["gitlabUrl"]).rstrip("/")
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+(:[0-9]+)?", base):
        raise PublishError("manifest gitlabUrl must be https://<host>")
    path = repo["projectPath"]
    if not _PROJECT_PATH.match(path) or ".." in path:
        raise PublishError(f"manifest projectPath {path!r} is malformed")
    override = repo.get("cloneUrl")
    if override:
        if not re.fullmatch(r"file:///[A-Za-z0-9._/-]+", str(override)):
            raise PublishError("manifest cloneUrl may only be a file:// path")
        return str(override)
    return f"{base}/{path}.git"


def _cache(root: Path, name: str) -> Path:
    cache = root / "cache" / f"{name}.git"
    if not (cache / "HEAD").exists():
        cache.mkdir(parents=True, exist_ok=True)
        _git(cache, "init", "--quiet", "--bare")
    return cache


# --- package ---------------------------------------------------------------------


def read_package(package: Path, expected_sha: str) -> bytes:
    with package.open("rb") as fh:
        data = fh.read(MAX_TOTAL + 1)
    if len(data) > MAX_TOTAL:
        raise PublishError("package is too large")
    if hashlib.sha256(data).hexdigest() != expected_sha.lower():
        raise PublishError("package SHA-256 does not match the message")
    return data


def extract(data: bytes, dest: Path) -> dict[str, bytes]:
    """Extract the exact hashed bytes; ``dest`` must be a fresh, empty directory."""
    members: dict[str, bytes] = {}
    total = 0
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as tar:
        for m in tar:
            if len(members) >= MAX_MEMBERS:
                raise PublishError("package has too many members")
            if m.type not in (tarfile.REGTYPE, tarfile.AREGTYPE) or m.sparse:
                raise PublishError(f"package member {m.name!r} is not a plain file")
            if any(k.startswith("GNU.sparse") for k in m.pax_headers):
                raise PublishError(f"package member {m.name!r} is sparse")
            if m.name not in MAX_SMALL and not _BUNDLE.match(m.name):
                raise PublishError(f"unexpected package member {m.name!r}")
            if m.name in members:
                raise PublishError(f"duplicate package member {m.name!r}")
            total += m.size
            if m.size > MAX_SMALL.get(m.name, MAX_TOTAL) or total > MAX_TOTAL:
                raise PublishError(f"package member {m.name} is too large")
            src = tar.extractfile(m)
            assert src is not None
            content = src.read(m.size + 1)
            if len(content) != m.size:
                raise PublishError(f"package member {m.name} is truncated")
            members[m.name] = content
    missing = set(MAX_SMALL) - set(members)
    if missing:
        raise PublishError(f"package is missing {sorted(missing)}")
    for name, content in members.items():
        if name.endswith(".bundle"):
            fd = os.open(
                dest / name,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                0o600,
            )
            with os.fdopen(fd, "wb") as fh:
                fh.write(content)
    return members


def _json(members: dict[str, bytes], name: str) -> Any:
    try:
        return json.loads(members[name].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PublishError(f"{name} is not valid JSON") from exc


def _refuse_writing(findings: list[str]) -> None:
    if findings:
        shown = "; ".join(findings[:STE_SHOWN])
        more = len(findings) - STE_SHOWN
        raise PublishError(
            "package text does not follow ASD-STE100: "
            + shown
            + (f" (+{more} more)" if more > 0 else "")
        )


def check_writing(
    check: SteCheck, note_body: str, draft_title: str, header: str | None = None
) -> None:
    """Refuse a note or Draft MR title with ASD-STE100 findings: nothing non-STE is posted.

    ``note_body`` is the text that is posted: ``safe_note(note.md)``. With
    ``header``, its first line must be exactly that (``khrjob.reply_header``).
    """
    _refuse_writing(
        note_findings(check, "note.md", note_body, header=header)
        + ste_title_findings(check, "draftTitle", draft_title.removeprefix("Draft: "))
    )


def safe_note(text: str) -> str:
    """Escape every line GitLab would run as a quick action (``/close``, ``/ready``…).

    HTML comments are escaped too, so package text can never carry (or forge) the
    publisher's dedupe marker.
    """
    text = text.replace("<!--", "&lt;!--")
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    return "\n".join(
        "\\" + line.lstrip() if _QUICK_ACTION.match(line) else line for line in lines
    )


# --- journal ---------------------------------------------------------------------


def _log_path(root: Path) -> Path:
    return root / "publish-log.jsonl"


def read_log(root: Path) -> list[dict[str, Any]]:
    path = _log_path(root)
    if not path.exists():
        return []
    entries = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            # A torn line is an interrupted append. Every step is reconciled
            # from GitLab (remote tip, MR listing, note marker), so losing the
            # record never repeats a write.
            continue
        if isinstance(entry, dict):
            entries.append(entry)
    return entries


def append_log(root: Path, entry: dict[str, Any]) -> None:
    path = _log_path(root)
    torn = False
    if path.exists() and path.stat().st_size:
        with path.open("rb") as fh:
            fh.seek(-1, os.SEEK_END)
            torn = fh.read(1) != b"\n"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as fh:
        line = json.dumps({**entry, "at": now_iso()}, sort_keys=True) + "\n"
        fh.write(("\n" if torn else "") + line)
        fh.flush()
        os.fsync(fh.fileno())


def _pushed(log: list[dict[str, Any]], project_id: int, topic: str) -> set[str]:
    """Heads this publisher pushed (or was about to push, after full verification)."""
    return {
        e["head"]
        for e in log
        if e.get("kind") in ("push", "push-intent")
        and e.get("projectId") == project_id
        and e.get("topicBranch") == topic
    }


def _mr_claimed(log: list[dict[str, Any]], project_id: int, topic: str) -> set[int]:
    """MR iids this publisher recorded, plus 0 if it ever attempted a creation."""
    out: set[int] = set()
    for e in log:
        if e.get("projectId") == project_id and e.get("sourceBranch") == topic:
            if e.get("kind") == "mr":
                out.add(e["iid"])
            elif e.get("kind") == "mr-intent":
                out.add(0)
    return out


# --- verify ----------------------------------------------------------------------


def _target_allowed(policy: str, target: str) -> bool:
    if policy == "newer-of-main-master":
        return target in ("main", "master")
    return target == policy


def _newer_of_main_master(cache: Path, url: str) -> str:
    """The prepare-time rule: the descendant wins, else the newer committer date, ties main."""
    remote = _remote_heads(cache, url, "main", "master")
    if len(remote) < 2:
        if not remote:
            raise PublishError("neither main nor master is on the remote")
        return next(iter(remote))
    _git(
        cache,
        "fetch",
        "--quiet",
        "--no-tags",
        "--upload-pack=git-upload-pack",
        "--",
        url,
        "+refs/heads/main:refs/khr/remote/main",
        "+refs/heads/master:refs/khr/remote/master",
    )
    main, master = "refs/khr/remote/main", "refs/khr/remote/master"
    if _is_ancestor(cache, master, main):
        return "main"
    if _is_ancestor(cache, main, master):
        return "master"
    when = {
        b: int(
            _git(
                cache,
                "log",
                "-1",
                "--no-show-signature",
                "--encoding=UTF-8",
                "--format=%ct",
                ref,
            ).stdout
        )
        for b, ref in (("main", main), ("master", master))
    }
    return "master" if when["master"] > when["main"] else "main"


def _positive(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v > 0


_DISCUSSION = re.compile(r"^[0-9a-f]{1,64}$")


def note_target(request: Any) -> tuple[str, int, int, int | None]:
    """``(kind, project_id, iid, note_id)`` from ``request.json``.

    ``note_id`` is optional; ``discussion_id`` is optional, for an MR request
    with a note id only (see ``request_discussion``).
    """
    keys = {"project_id", "kind", "iid"}
    if not isinstance(request, dict) or not (
        keys <= set(request) <= keys | {"note_id", "discussion_id"}
    ):
        raise PublishError(
            "request.json must hold exactly project_id, kind, iid and maybe "
            "note_id and discussion_id"
        )
    kind, pid, iid = request["kind"], request["project_id"], request["iid"]
    note_id = request.get("note_id")
    disc = request.get("discussion_id")
    if (
        kind not in ("issue", "mr")
        or not all(_positive(v) for v in (pid, iid))
        or (note_id is not None and not _positive(note_id))
        or (
            disc is not None
            and (
                kind != "mr"
                or note_id is None
                or not isinstance(disc, str)
                or not _DISCUSSION.match(disc)
            )
        )
    ):
        raise PublishError("request.json has an invalid note target")
    return kind, pid, iid, note_id


def request_discussion(request: dict[str, Any]) -> str | None:
    """The request's MR discussion id, after ``note_target`` checked it."""
    return request.get("discussion_id")


def _disc(request: dict[str, Any]) -> dict[str, str]:
    disc = request_discussion(request)
    return {"discussionId": disc} if disc is not None else {}


def resolve_discussion(reader: Api, note: dict[str, Any]) -> dict[str, Any]:
    """Put a reply to an MR request into the request's discussion, as khrbot does.

    For an MR note with a ``noteId``, the one discussion that holds that note is
    found by listing the MR's discussions; a ``discussionId`` already given must
    be that one. No match, or more than one, refuses. An issue reply, or an MR
    reply without a note id, stays a top-level note.
    """
    if note["kind"] != "mr" or note.get("noteId") is None:
        return note
    base = f"{_project(note['projectId'])}/merge_requests/{note['iid']}"
    matches = [
        str(d.get("id"))
        for d in _list(reader, f"{base}/discussions")
        if any(n.get("id") == note["noteId"] for n in d.get("notes") or [])
    ]
    if len(matches) != 1 or not _DISCUSSION.match(matches[0]):
        raise PublishError(
            f"note {note['noteId']} is not in exactly one discussion of MR !{note['iid']}"
        )
    given = note.get("discussionId")
    if given is not None and given != matches[0]:
        raise PublishError("the request's discussion does not hold its note")
    return {**note, "discussionId": matches[0]}


def _check_job(outcome: Any) -> None:
    if not isinstance(outcome, dict):
        raise PublishError("outcome.json is not an object")
    job = outcome.get("job", "")
    if not isinstance(job, str) or not _JOB.match(job):
        raise PublishError("outcome job name is malformed")


def _check_request(request: Any, outcome: Any) -> tuple[str, int, int]:
    kind, pid, iid, _ = note_target(request)
    if not isinstance(outcome, dict):
        raise PublishError("outcome.json is not an object")
    job = outcome.get("job", "")
    if not isinstance(job, str) or not _JOB.match(job):
        raise PublishError("outcome job name is malformed")
    if outcome.get("status") != "complete" or outcome.get("incidents"):
        raise PublishError(
            f"outcome status {outcome.get('status')!r} is not publishable"
        )
    change_set = outcome.get("changeSet", "")
    if not isinstance(change_set, str) or not _CHANGE_SET.match(change_set):
        raise PublishError("outcome change set is malformed")
    # An MR follow-up continues the change set of the issue that created the MR.
    if kind == "issue" and change_set != f"p{pid}:issue:{iid}":
        raise PublishError("outcome change set does not match the note target")
    title = outcome.get("draftTitle", "")
    if not (
        isinstance(title, str)
        and title.startswith("Draft: ")
        and len(title) <= 255
        and "\n" not in title
    ):
        raise PublishError("outcome Draft MR title is malformed")
    return kind, pid, iid


def check_note_target(
    api: Api,
    manifest: dict[str, Any],
    log: list[dict[str, Any]],
    kind: str,
    pid: int,
    iid: int,
    own_mr: bool,
    note_id: int | None = None,
    me: int | None = None,
) -> dict[str, Any]:
    """The note target is in the job scope, private, and exists; it is returned.

    With ``own_mr``, an MR target must be one this publisher created, or, given
    the bot account's id ``me``, one that account authored (the source bot's MRs
    belong to the same account). The target comes from a package, which
    khrbotnv chose. With ``note_id``, that note must exist on the target (a
    template reply goes only where a request was made).
    """
    if manifest.get("jobRepositories", {}).get(str(pid)) is None:
        raise PublishError(f"project {pid} is not in the manifest's job scope")
    note_project = api("GET", _project(pid), None)
    if note_project.get("visibility") != "private" or note_project.get("id") != pid:
        raise PublishError(f"project {pid} is not a private project")
    coll = "issues" if kind == "issue" else "merge_requests"
    target_obj = api("GET", f"{_project(pid)}/{coll}/{iid}", None)
    if not isinstance(target_obj, dict) or target_obj.get("iid") != iid:
        raise PublishError(f"{kind} {iid} does not exist in project {pid}")
    if own_mr and kind == "mr" and not mr_owned(log, pid, target_obj, me):
        raise PublishError(
            f"MR !{iid} in project {pid} is not owned by the bot account"
        )
    if note_id is not None:
        found = api("GET", f"{_project(pid)}/{coll}/{iid}/notes/{note_id}", None)
        if not isinstance(found, dict) or found.get("id") != note_id:
            raise PublishError(f"note {note_id} is not on {kind} {iid}")
    return target_obj


def mr_title(source: dict[str, Any]) -> str:
    """``Draft: khrbot: <the issue or MR title>``, as the source bot titled its MRs.

    The title is the request's own issue or MR title, read from GitLab, on one
    line and cut to GitLab's 255 characters.
    """
    text = " ".join(str(source.get("title") or "").split())
    if not text:
        raise PublishError("the request's issue or MR has no title")
    return (MR_TITLE_PREFIX + text)[:255]


def mr_owned(
    log: list[dict[str, Any]], pid: int, mr: dict[str, Any], me: int | None
) -> bool:
    """Whether the MR is this publisher's (journal) or authored by the bot account ``me``."""
    if any(
        e.get("kind") == "mr" and e.get("projectId") == pid and e.get("iid") == mr["iid"]
        for e in log
    ):
        return True
    return me is not None and (mr.get("author") or {}).get("id") == me


# --- owned MRs: what a follow-up may continue -------------------------------------

#: The source bot's handover manifest, copied here at cutover (CUTOVER.md C3).
HANDOVER_NAME = "khr-handover.json"


def change_set_records(
    root: Path, log: list[dict[str, Any]], manifest: dict[str, Any], me: int
) -> list[dict[str, Any]]:
    """The record of which MR belongs to which thread's change set.

    Two sources, both written by the bot account's own publishers: the source
    bot's publications in the handover manifest (``<root>/khr-handover.json``,
    validated; it must be for this account and this deployment), and the MRs
    this publisher created. Each record is ``{projectId, iid, sourceBranch,
    thread}``, ``thread`` being ``p<P>:<issue|mr>:<iid>`` of the request that
    created the MR. A record says nothing about the MR now: every use reads the
    MR on GitLab again (``check_owned_mr``).
    """
    records = [
        {k: e[k] for k in ("projectId", "iid", "sourceBranch", "thread")}
        for e in log
        if e.get("kind") == "mr"
        and isinstance(e.get("thread"), str)
        and _positive(e.get("projectId"))
        and _positive(e.get("iid"))
    ]
    path = root / HANDOVER_NAME
    if not path.exists():
        return records
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PublishError(f"{HANDOVER_NAME} cannot be read: {exc}") from None
    problems = validate_manifest.validate(doc)
    if problems:
        raise PublishError(f"{HANDOVER_NAME} is not valid: {problems[:3]}")
    if doc["account"]["userId"] != me:
        raise PublishError(f"{HANDOVER_NAME} is for another account")
    try:
        dep = deployment_id(manifest)
    except JobError as exc:
        raise PublishError(str(exc)) from None
    if doc["source"]["deploymentId"] != dep:
        raise PublishError(f"{HANDOVER_NAME} is for another deployment than {dep}")
    requests = {r["jobId"]: r for r in doc["requests"] if r.get("jobId")}
    for pub in doc["publications"]:
        req = requests.get(pub["jobId"])
        if pub["mergeRequestIid"] is None or req is None:
            continue
        kind = "issue" if req["noteableType"] == "Issue" else "mr"
        records.append(
            {
                "projectId": pub["projectId"],
                "iid": pub["mergeRequestIid"],
                "sourceBranch": pub["topicBranch"],
                "thread": f"p{req['projectId']}:{kind}:{req['noteableIid']}",
            }
        )
    return records


def _protected(api: Api, project_id: int, branch: str) -> bool:
    """Whether any protected-branch rule of the project (``*`` wildcards included) names ``branch``."""
    for rule in _list(api, f"{_project(project_id)}/protected_branches"):
        parts = str(rule.get("name", "")).split("*")
        if re.fullmatch(".*".join(re.escape(p) for p in parts), branch, re.DOTALL):
            return True
    return False


def check_owned_mr(
    api: Api,
    project: dict[str, Any],
    iid: int,
    me: int,
    branch: str | None = None,
    target: str | None = None,
) -> dict[str, Any]:
    """The open MR ``!iid`` of ``project`` that the bot account owns, read from GitLab.

    The source bot's contract: it adds commits only to an MR that it owns. So an
    MR is continued only when it is open, its author is this account, it comes
    from the same project (no fork), no merge is set to run when its pipeline
    succeeds, and its source branch is a plain branch name that is not the
    target, not the project's default branch, not ``main``/``master`` and not
    protected by any rule. Draft or ready does not matter. ``branch`` and
    ``target`` pin the branches the plan named. Raises ``PublishError``.
    """
    pid = project["id"]
    mr = api("GET", f"{_project(pid)}/merge_requests/{iid}", None)
    if not isinstance(mr, dict) or mr.get("iid") != iid:
        raise PublishError(f"MR !{iid} does not exist in project {pid}")
    source = mr.get("source_branch")
    if mr.get("state") != "opened":
        raise PublishError(
            f"MR !{iid} is {mr.get('state')}; only an open MR is continued"
        )
    if (mr.get("author") or {}).get("id") != me:
        raise PublishError(f"MR !{iid} is not owned by the bot account")
    if mr.get("source_project_id") != pid or mr.get("target_project_id") != pid:
        raise PublishError(f"MR !{iid} comes from another project")
    if mr.get("merge_when_pipeline_succeeds"):
        raise PublishError(f"MR !{iid} is set to merge when its pipeline succeeds")
    if (
        not isinstance(source, str)
        or not CONTINUED_REF.match(f"refs/heads/{source}")
        or source in NEVER_CONTINUED
        or source == mr.get("target_branch")
        or source == project.get("default_branch")
    ):
        raise PublishError(f"MR !{iid}: its source branch is never continued")
    if branch is not None and source != branch:
        raise PublishError(f"MR !{iid} no longer comes from {branch}")
    if target is not None and mr.get("target_branch") != target:
        raise PublishError(f"MR !{iid} no longer targets {target}")
    if not _SHA.match(str(mr.get("sha", ""))):
        raise PublishError(f"MR !{iid} has no head commit")
    if _protected(api, pid, source):
        raise PublishError(f"MR !{iid}: {source} is a protected branch")
    return mr


def notes_path(note: dict[str, Any]) -> str:
    """The note target's notes; a reply in an MR discussion goes to that discussion."""
    coll = "issues" if note["kind"] == "issue" else "merge_requests"
    target = f"{_project(note['projectId'])}/{coll}/{note['iid']}"
    if note.get("discussionId") is not None:
        target += f"/discussions/{note['discussionId']}"
    return target + "/notes"


def award_path(note: dict[str, Any]) -> str:
    """The award emoji list of the request's own note (by numeric ids only)."""
    coll = "issues" if note["kind"] == "issue" else "merge_requests"
    return (
        f"/projects/{int(note['projectId'])}/{coll}/{int(note['iid'])}"
        f"/notes/{int(note['noteId'])}/award_emoji"
    )


def _thread_notes(api: Api, path: str, me: int) -> list[str]:
    """The bodies of this account's notes where a reply goes, trailing space removed.

    For a discussion, only that discussion's notes are read: the source bot
    looks for its markers there too.
    """
    if "/discussions/" in path:
        found = api("GET", path.removesuffix("/notes"), None)
        if not isinstance(found, dict) or not isinstance(found.get("notes"), list):
            raise PublishError("the reply discussion does not exist")
        existing = found["notes"]
    else:
        existing = _list(api, f"{path}?sort=desc&order_by=created_at")
    return [
        str(n.get("body", "")).rstrip()
        for n in existing
        if isinstance(n, dict) and (n.get("author") or {}).get("id") == me
    ]


def noted(api: Api, path: str, marker: str, me: int) -> bool:
    """Whether this account already posted a note ending with ``marker`` there."""
    return any(body.endswith(marker) for body in _thread_notes(api, path, me))


def note_request(note: dict[str, Any]) -> dict[str, Any]:
    """A note target as the request fields that khrjob's id formulas read."""
    return {
        "kind": note["kind"],
        "project_id": note["projectId"],
        "iid": note["iid"],
        "note_id": note.get("noteId"),
        "discussion_id": note.get("discussionId"),
    }


def note_source_key(manifest: dict[str, Any], note: dict[str, Any]) -> str:
    """The source bot's job id for the request ``note`` answers (``khrjob.source_key``)."""
    try:
        return source_key(note_request(note), deployment_id(manifest))
    except JobError as exc:
        raise PublishError(f"no source key for the request: {exc}") from None


def answered(api: Api, path: str, key: str, me: int) -> tuple[str, str] | None:
    """A terminal reply this account already posted for ``key`` there: (kind, body).

    Only a note's trailing marker counts, as for the source bot. Either bot's
    reply counts: the source bot posted as the same account, with the same marker.
    """
    ends = {reply_marker(kind, key): kind for kind in TERMINAL_KINDS}
    for body in _thread_notes(api, path, me):
        for end, kind in ends.items():
            if body.endswith(end):
                return kind, body
    return None


def mark_todo(
    api: WriteGuard, root: Path, key: str, note: dict[str, Any]
) -> dict[str, Any]:
    """Mark the request's own pending to-do done: one to-do, found by its note.

    Never ``POST /todos/mark_as_done`` (every to-do). A to-do that is already
    done, or not found, is left alone. A failure here never undoes the reply or
    the publication: intake reads done and pending to-dos alike, so a to-do that
    stays pending does not repeat a request.
    """
    note_id = note.get("noteId")
    if note_id is None:
        return {"todo": None}
    target_type = "Issue" if note["kind"] == "issue" else "MergeRequest"
    q = urllib.parse.urlencode(
        {"state": "pending", "type": target_type, "project_id": note["projectId"]}
    )
    try:
        todos = _list(api, f"/todos?{q}")
        mine = [
            t
            for t in todos
            if str(t.get("target_url", "")).endswith(f"#note_{note_id}")
            and (t.get("target") or {}).get("iid") == note["iid"]
            and (t.get("project") or {}).get("id") == note["projectId"]
        ]
        if len(mine) != 1:
            return {"todo": None, "todoFound": len(mine)}
        todo_id = mine[0]["id"]
        api.allow_todo(todo_id)
        append_log(root, {"kind": "todo-intent", "key": key, "todo": todo_id})
        api("POST", f"/todos/{todo_id}/mark_as_done", None)
        append_log(root, {"kind": "todo", "key": key, "todo": todo_id})
        return {"todo": todo_id}
    except PublishError as exc:
        return {"todo": None, "todoError": str(exc)[:200]}


def award_eyes(root: Path, api: Api, key: str, note: dict[str, Any]) -> dict[str, Any]:
    """Give the request's own note the "eyes" award once, then mark its to-do done.

    The award list is read first: an "eyes" this account already gave counts as
    done, and so does a 409 (GitLab's answer to a repeated award). Journaled like
    a reply, so a later run returns the recorded result and writes nothing.
    """
    log = read_log(root)
    done = [e for e in log if e.get("kind") == "award-done" and e.get("key") == key]
    if done:
        return {**done[-1]["result"], "repeat": True}
    guard = WriteGuard(api)  # no note, MR or push: the award and the to-do only
    path = guard.allow_award(note)
    me = guard("GET", "/user", None)["id"]
    already = any(
        a.get("name") == ACK_EMOJI and (a.get("user") or {}).get("id") == me
        for a in _list(guard, path)
    )
    if not already:
        append_log(root, {"kind": "award-intent", "key": key})
        try:
            guard("POST", path, {"name": ACK_EMOJI})
        except ConflictPublishError:
            already = True
    result = {
        "awarded": True,
        "repeatAward": already,
        **mark_todo(guard, root, key, note),
    }
    append_log(root, {"kind": "award-done", "key": key, "result": result})
    return result


def _private_project(api: Api, conf: dict[str, Any]) -> dict[str, Any]:
    """The manifest repository's GitLab project; it must be private and at that path."""
    project = api("GET", _project(conf["projectPath"]), None)
    if (
        not isinstance(project, dict)
        or project.get("visibility") != "private"
        or project.get("path_with_namespace") != conf["projectPath"]
    ):
        raise PublishError(f"{conf['projectPath']} is not a private project")
    return project


def _verify_repository(
    r: dict[str, Any],
    ctx: dict[str, Any],
) -> dict[str, Any]:
    manifest, root, api, log = ctx["manifest"], ctx["root"], ctx["api"], ctx["log"]
    name, pid = r["name"], ctx["pid"]
    conf = ctx["by_name"].get(name)
    if (
        conf is None
        or name not in ctx["scope"]
        or conf["projectPath"] != r.get("projectPath")
    ):
        raise PublishError(
            f"repository {name!r} is not in the manifest for project {pid}"
        )
    if r.get("problems"):
        raise PublishError(f"{name} has finish-step problems")
    base, head = r.get("base", ""), r.get("head", "")
    if not (_SHA.match(base) and _SHA.match(head)) or base == head:
        raise PublishError(f"{name} base/head are malformed")
    if r.get("continues") is not None:
        return _verify_continued(r, ctx, conf, _private_project(api, conf))
    topic = ctx["topic"]
    target = r.get("targetBranch", "")
    if (
        r.get("topicBranch") != topic
        or not isinstance(target, str)
        or not _BRANCH.match(target)
        or not _target_allowed(conf.get("targetBranch", "newer-of-main-master"), target)
    ):
        raise PublishError(f"{name} topic or target branch is not allowed")
    project = _private_project(api, conf)
    url = clone_url(manifest, conf)
    cache = _cache(root, name)
    if conf.get(
        "targetBranch", "newer-of-main-master"
    ) == "newer-of-main-master" and target != _newer_of_main_master(cache, url):
        raise PublishError(f"{name}: {target} is not the newer of main and master")
    remote = _remote_heads(cache, url, target, topic)
    if target not in remote:
        raise PublishError(f"{name}: target branch {target} is not on the remote")
    pushed = _pushed(log, project["id"], topic)
    if topic in remote and remote[topic] not in pushed:
        raise PublishError(f"{name}: remote {topic} was not pushed by this publisher")
    specs = [f"+refs/heads/{target}:refs/khr/remote/target"]
    if topic in remote:
        specs.append(f"+refs/heads/{topic}:refs/khr/remote/topic")
    _git(
        cache,
        "fetch",
        "--quiet",
        "--no-tags",
        "--upload-pack=git-upload-pack",
        "--",
        url,
        *specs,
    )
    target_sha = _git(cache, "rev-parse", "refs/khr/remote/target").stdout.strip()
    quarantine = _import_bundle(ctx, name, cache, topic, head)
    if not (_is_ancestor(quarantine, base, target_sha) or base in pushed):
        raise PublishError(
            f"{name}: base {base[:12]} is neither on {target} nor a head this publisher pushed"
        )
    if not _is_ancestor(quarantine, base, head):
        raise PublishError(f"{name}: head does not descend from the base")
    if topic in remote and not _is_ancestor(quarantine, remote[topic], head):
        raise PublishError(
            f"{name}: remote {topic} has commits the package lacks (not a fast-forward)"
        )
    shas = _check_commits(ctx, name, quarantine, base, head, r)
    return {
        "repository": name,
        "projectId": project["id"],
        "projectPath": conf["projectPath"],
        "url": url,
        "base": base,
        "head": head,
        "topicBranch": topic,
        "targetBranch": target,
        "remoteTopic": remote.get(topic),
        "quarantine": str(quarantine),
        "commits": len(shas),
    }


def _import_bundle(
    ctx: dict[str, Any], name: str, cache: Path, topic: str, head: str
) -> Path:
    """Import the bundle into a per-run quarantine; it must name exactly ``topic`` at ``head``.

    Untrusted bundle objects go into a quarantine that borrows the cache's
    objects (alternates) and is discarded on every exit: a rejected bundle never
    leaves anything in the persistent cache.
    """
    work = ctx["work"]
    quarantine = work / f"{name}.git"
    quarantine.mkdir()
    _git(quarantine, "init", "--quiet", "--bare")
    (quarantine / "objects" / "info" / "alternates").write_text(
        str((cache / "objects").resolve()) + "\n"
    )
    bundle = work / f"{name}.bundle"
    _git(quarantine, "bundle", "verify", "--quiet", str(bundle))
    heads = _git(quarantine, "bundle", "list-heads", str(bundle)).stdout.split("\n")
    if [h for h in heads if h] != [f"{head} refs/heads/{topic}"]:
        raise PublishError(
            f"{name}: bundle must name exactly {topic} at the outcome head"
        )
    _git(
        quarantine,
        "fetch",
        "--quiet",
        "--no-tags",
        "--upload-pack=git-upload-pack",
        "--",
        str(bundle),
        f"+refs/heads/{topic}:refs/khr/bundle/head",
    )
    if _git(quarantine, "rev-parse", "refs/khr/bundle/head").stdout.strip() != head:
        raise PublishError(f"{name}: bundle head differs from the outcome")
    return quarantine


def _check_commits(
    ctx: dict[str, Any],
    name: str,
    quarantine: Path,
    base: str,
    head: str,
    r: dict[str, Any],
) -> list[str]:
    """The commits ``base..head``: no merge, all by the manifest identity, the outcome's, STE."""
    records = _git(
        quarantine,
        "log",
        "--no-show-signature",
        "--encoding=UTF-8",
        "--format=%x1e%H%x00%P%x00%an%x00%ae%x00%cn%x00%ce%x00%B",
        f"{base}..{head}",
    ).stdout.split("\x1e")
    shas = []
    writing: list[str] = []
    for record in records:
        if not record.strip():
            continue
        sha, parents, an, ae, cn, ce, message = record.split("\0", 6)
        writing += commit_message_findings(ctx["ste"], sha, message)
        if " " in parents:
            raise PublishError(f"{name}: commit {sha[:12]} is a merge")
        if (an, ae) != ctx["identity"] or (cn, ce) != ctx["identity"]:
            raise PublishError(
                f"{name}: commit {sha[:12]} is not by the configured identity"
            )
        shas.append(sha)
    if shas != [c.get("sha") for c in r.get("commits", [])]:
        raise PublishError(f"{name}: commits differ from the outcome")
    _refuse_writing([f"{name}: {f}" for f in writing])
    return shas


def _verify_continued(
    r: dict[str, Any], ctx: dict[str, Any], conf: dict[str, Any], project: dict
) -> dict[str, Any]:
    """A repository that adds commits to the existing branch of an MR of the change set.

    The MR is the one the request was made on, or one the change-set record
    (``change_set_records``) puts in the request's thread, or, for an MR
    request, a record from the same source branch as that MR (made by the same
    job). It is re-read here (``check_owned_mr``). The bundle names the job's
    own branch; the push goes to the MR's source branch. That branch must exist
    at the MR's head, and its tip must be the job's base, or a head this
    publisher pushed there that descends from the base. The head must
    fast-forward the tip. The new commits are checked like any other.
    """
    manifest, root, log = ctx["manifest"], ctx["root"], ctx["log"]
    name, base, head = r["name"], r["base"], r["head"]
    cont = r["continues"]
    tagged = ctx.get("tagged")
    keys = {"mergeRequestIid", "sourceBranch"}
    if (
        not isinstance(cont, dict)
        or not keys <= set(cont) <= keys | {"head"}
        or not _positive(cont["mergeRequestIid"])
        or not isinstance(cont["sourceBranch"], str)
    ):
        raise PublishError(f"{name}: continues is malformed")
    iid, branch = cont["mergeRequestIid"], cont["sourceBranch"]
    if tagged is None or (project["id"], iid) != (tagged["projectId"], tagged["iid"]):
        recorded = [
            e
            for e in ctx["records"]
            if (e["projectId"], e["iid"], e["sourceBranch"])
            == (project["id"], iid, branch)
            and (
                e["thread"] in ctx["threads"]
                # A source-bot branch names its request (the digest of the source
                # key), so the same branch in another project is the same change set.
                or (
                    tagged is not None
                    and e["sourceBranch"] == tagged["sourceBranch"]
                    and BRANCH.fullmatch(branch) is not None
                )
            )
        ]
        if not recorded:
            raise PublishError(
                f"{name}: MR !{iid} from {branch} is not in the change set of this "
                "request (the handover publications and this publisher's MRs)"
            )
    topic = ctx["topic"]
    target = r.get("targetBranch", "")
    if (
        r.get("topicBranch") != topic
        or not isinstance(target, str)
        or not _BRANCH.match(target)
        or not _target_allowed(conf.get("targetBranch", "newer-of-main-master"), target)
    ):
        raise PublishError(f"{name} topic or target branch is not allowed")
    mr = check_owned_mr(ctx["api"], project, iid, ctx["me"], branch, target)
    url = clone_url(manifest, conf)
    cache = _cache(root, name)
    remote = _remote_heads(cache, url, target, branch)
    if target not in remote:
        raise PublishError(f"{name}: target branch {target} is not on the remote")
    tip = remote.get(branch)
    if tip is None or tip != mr["sha"]:
        raise PublishError(f"{name}: MR !{iid} branch {branch} is not at the MR head")
    if tip != base and tip not in _pushed(log, project["id"], branch):
        raise PublishError(
            f"{name}: MR !{iid} branch moved since the job started (not a fast-forward)"
        )
    _git(
        cache,
        "fetch",
        "--quiet",
        "--no-tags",
        "--upload-pack=git-upload-pack",
        "--",
        url,
        f"+refs/heads/{branch}:refs/khr/remote/topic",
    )
    quarantine = _import_bundle(ctx, name, cache, topic, head)
    if not _is_ancestor(quarantine, base, head):
        raise PublishError(f"{name}: head does not descend from the base")
    if not (_is_ancestor(quarantine, base, tip) and _is_ancestor(quarantine, tip, head)):
        raise PublishError(
            f"{name}: MR !{iid} branch has commits the package lacks (not a fast-forward)"
        )
    shas = _check_commits(ctx, name, quarantine, base, head, r)
    return {
        "repository": name,
        "projectId": project["id"],
        "projectPath": conf["projectPath"],
        "url": url,
        "base": base,
        "head": head,
        "topicBranch": branch,
        "targetBranch": target,
        "remoteTopic": tip,
        "quarantine": str(quarantine),
        "commits": len(shas),
        "continues": {"iid": iid, "webUrl": mr["web_url"]},
    }


def verify(
    package: Path,
    expected_sha: str,
    manifest: dict[str, Any],
    work: Path,
    root: Path,
    api: Api,
) -> tuple[dict[str, Any], str]:
    if manifest.get("schema") != 1:
        raise PublishError("unsupported manifest schema")
    members = extract(read_package(package, expected_sha), work)
    outcome = _json(members, "outcome.json")
    request = _json(members, "request.json")
    kind, pid, iid = _check_request(request, outcome)
    nid = note_target(request)[3]
    try:
        note_text = members["note.md"].decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PublishError("note.md is not UTF-8") from exc
    try:
        header = reply_header(request, "complete")  # the source bot's first line
    except JobError as exc:
        raise PublishError(f"no job line for the request: {exc}") from None
    check = load_ste_checker()  # a missing checker refuses the package
    check_writing(check, safe_note(note_text), outcome["draftTitle"], header)
    scope = manifest.get("jobRepositories", {}).get(str(pid))
    names = [r["name"] for r in manifest["repositories"]]
    if len(names) != len(set(names)):
        raise PublishError("manifest has duplicate repository names")
    try:
        # The source bot's branch for this request: the same in every repository.
        topic = topic_branch(request, deployment_id(manifest))
    except JobError as exc:
        raise PublishError(f"no job branch for the request: {exc}") from None
    log = read_log(root)
    me = api("GET", "/user", None)["id"]
    # The note goes where the request was made, a person's MR too (the source
    # bot replied there): the request's trigger note must be on it.
    source = check_note_target(
        api, manifest, log, kind, pid, iid, own_mr=False, note_id=nid, me=me
    )
    # Only an MR the bot account owns is continued; a person's MR never is.
    owned = kind == "mr" and mr_owned(log, pid, source, me)
    title = mr_title(source)
    all_repos = outcome.get("repositories", [])
    if not isinstance(all_repos, list) or len(
        {r.get("name") for r in all_repos}
    ) != len(all_repos):
        raise PublishError("outcome repositories are malformed or duplicated")
    changed = [r for r in all_repos if r.get("changed")]
    if not changed:
        raise PublishError("outcome has no changed repository")
    bundles = {n for n in members if n.endswith(".bundle")}
    if bundles != {f"{r['name']}.bundle" for r in changed}:
        raise PublishError("package bundles do not match the changed repositories")
    records = (
        change_set_records(root, log, manifest, me)
        if any(r.get("continues") is not None for r in changed)
        else []
    )
    ctx = {
        "manifest": manifest,
        "root": root,
        "api": api,
        "log": log,
        "work": work,
        "job": outcome["job"],
        "pid": pid,
        "scope": scope,
        "by_name": {r["name"]: r for r in manifest["repositories"]},
        "identity": (manifest["identity"]["name"], manifest["identity"]["email"]),
        "ste": check,
        "me": me,
        "topic": topic,
        "thread": f"p{pid}:{kind}:{iid}",
        "records": records,
        # The request's change set: its thread, and the issue and every MR of
        # the change set that thread is in (khrjob.change_set_threads).
        "threads": change_set_threads(
            {f"p{pid}:{kind}:{iid}"},
            [(e["thread"], e["projectId"], e["iid"]) for e in records],
        ),
        "tagged": (
            {"projectId": pid, "iid": iid, "sourceBranch": source.get("source_branch")}
            if owned
            else None
        ),
    }
    repos = [_verify_repository(r, ctx) for r in changed]
    continued = [(r["projectId"], r["continues"]["iid"]) for r in repos if "continues" in r]
    if len(continued) != len(set(continued)):
        raise PublishError("two repositories continue the same MR")
    key = hashlib.sha256(
        json.dumps(
            {
                "job": outcome["job"],
                "note": [pid, kind, iid],
                "repos": sorted(
                    [r["projectId"], r["topicBranch"], r["targetBranch"], r["head"]]
                    for r in repos
                ),
            },
            sort_keys=True,
        ).encode()
    ).hexdigest()[:32]
    verified = {
        "schema": 2,
        "packageSha256": expected_sha.lower(),
        "publicationKey": key,
        "job": outcome["job"],
        "changeSet": outcome["changeSet"],
        "draftTitle": outcome["draftTitle"],
        "mrTitle": title,
        "thread": ctx["thread"],
        "note": resolve_discussion(
            api,
            {
                "projectId": pid,
                "kind": kind,
                "iid": iid,
                **({"noteId": nid} if nid is not None else {}),
                **_disc(request),
            },
        ),
        "repositories": repos,
        "verifiedAt": now_iso(),
    }
    # The reply's marker key: the trigger note, in its resolved discussion.
    verified["sourceKey"] = note_source_key(manifest, verified["note"])
    return verified, note_text


def plan(verified: dict[str, Any], note_text: str, work: Path) -> dict[str, Any]:
    p = {
        "schema": 2,
        "packageSha256": verified["packageSha256"],
        "publicationKey": verified["publicationKey"],
        "pushes": [
            {
                k: r[k]
                for k in (
                    "repository",
                    "projectId",
                    "url",
                    "head",
                    "topicBranch",
                    "remoteTopic",
                    "quarantine",
                )
            }
            for r in verified["repositories"]
        ],
        "mergeRequests": [
            {
                "repository": r["repository"],
                "projectId": r["projectId"],
                "sourceBranch": r["topicBranch"],
                "targetBranch": r["targetBranch"],
                "title": verified["mrTitle"],
                "thread": verified["thread"],
            }
            for r in verified["repositories"]
            if r.get("continues") is None
        ],
        # Existing MRs a follow-up adds commits to: never created, only re-checked and linked.
        "continuedMergeRequests": [
            {
                "repository": r["repository"],
                "projectId": r["projectId"],
                "iid": r["continues"]["iid"],
                "webUrl": r["continues"]["webUrl"],
                "sourceBranch": r["topicBranch"],
                "targetBranch": r["targetBranch"],
                "tip": r["remoteTopic"],
            }
            for r in verified["repositories"]
            if r.get("continues") is not None
        ],
        "note": {**verified["note"], "body": safe_note(note_text)},
        "sourceKey": verified["sourceKey"],
    }
    write_json(work / "plan.json", p)
    return p


# --- execute (operator-enabled only) ---------------------------------------------


def _list(api: Api, path: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for page in range(1, MAX_PAGES + 1):
        sep = "&" if "?" in path else "?"
        batch = api("GET", f"{path}{sep}per_page=100&page={page}", None)
        out += batch
        if len(batch) < 100:
            return out
    raise PublishError(f"too many results for {path.split('?')[0]}")


def _preflight_mr(
    api: Api, mr: dict[str, Any], me: int, log: list[dict[str, Any]]
) -> dict[str, Any] | None:
    """The publisher's own open Draft MR to reuse, None to create one, or refuse."""
    q = urllib.parse.urlencode({"source_branch": mr["sourceBranch"], "state": "all"})
    found = _list(api, f"{_project(mr['projectId'])}/merge_requests?{q}")
    claimed = _mr_claimed(log, mr["projectId"], mr["sourceBranch"])
    reuse = None
    for m in found:
        if m.get("author", {}).get("id") != me:
            raise PublishError(
                f"MR !{m.get('iid')} from {mr['sourceBranch']} is not this publisher's"
            )
        if m.get("source_project_id", mr["projectId"]) != mr["projectId"]:
            raise PublishError(f"MR !{m['iid']} comes from another project")
        if m["iid"] not in claimed and 0 not in claimed:
            raise PublishError(f"MR !{m['iid']} was not created by this publisher")
        if m.get("state") != "opened":
            raise PublishError(
                f"MR !{m['iid']} is {m.get('state')}; a closed or merged MR is never replaced"
            )
        if not m.get("draft") or m.get("target_branch") != mr["targetBranch"]:
            raise PublishError(
                f"MR !{m['iid']} is no longer a draft for {mr['targetBranch']}"
            )
        if reuse is not None:
            raise PublishError(f"several open MRs from {mr['sourceBranch']}")
        reuse = m
    return reuse


def _preflight_continued(api: Api, c: dict[str, Any], me: int) -> dict[str, Any]:
    """Read a continued MR again before any write: still owned, open, at the verified tip."""
    project = api("GET", _project(c["projectId"]), None)
    if not isinstance(project, dict) or project.get("id") != c["projectId"]:
        raise PublishError(f"project {c['projectId']} does not exist")
    mr = check_owned_mr(
        api, project, c["iid"], me, c["sourceBranch"], c["targetBranch"]
    )
    if mr["sha"] != c["tip"]:
        raise PublishError(f"MR !{c['iid']} moved since verification")
    return {"repository": c["repository"], "iid": c["iid"], "webUrl": c["webUrl"]}


def _push(root: Path, key: str, push: dict[str, Any], guard: WriteGuard) -> None:
    fields = {k: push[k] for k in ("projectId", "topicBranch", "head")}
    lease = f"refs/heads/{push['topicBranch']}:{push['remoteTopic'] or ''}"
    refspec = f"{push['head']}:refs/heads/{push['topicBranch']}"
    if push["remoteTopic"] != push["head"]:
        guard.push(push["url"], refspec, lease)
    append_log(root, {"kind": "push-intent", "key": key, **fields})
    if push["remoteTopic"] != push["head"]:
        _git(
            Path(push["quarantine"]),
            "push",
            "--porcelain",
            "--no-verify",
            "--receive-pack=git-receive-pack",
            f"--force-with-lease={lease}",
            "--",
            push["url"],
            refspec,
        )
    append_log(root, {"kind": "push", "key": key, **fields})


def _ensure_mr(
    root: Path, key: str, api: Api, mr: dict[str, Any], m: dict[str, Any] | None
) -> dict[str, Any]:
    if m is None:
        append_log(
            root,
            {
                "kind": "mr-intent",
                "key": key,
                "projectId": mr["projectId"],
                "sourceBranch": mr["sourceBranch"],
            },
        )
        m = api(
            "POST",
            f"{_project(mr['projectId'])}/merge_requests",
            {
                "source_branch": mr["sourceBranch"],
                "target_branch": mr["targetBranch"],
                "title": mr["title"],
                "remove_source_branch": False,
                "squash": False,
            },
        )
    if m["iid"] not in _mr_claimed(read_log(root), mr["projectId"], mr["sourceBranch"]):
        append_log(
            root,
            {
                "kind": "mr",
                "key": key,
                "projectId": mr["projectId"],
                "iid": m["iid"],
                "sourceBranch": mr["sourceBranch"],
                "webUrl": m["web_url"],
                # The thread whose change set the MR belongs to (change_set_records).
                "thread": mr["thread"],
            },
        )
    return {"repository": mr["repository"], "iid": m["iid"], "webUrl": m["web_url"]}


def preflight_new_mrs(
    api: Api, mrs: list[dict[str, Any]], me: int, log: list[dict[str, Any]]
) -> dict[tuple[int, str], dict[str, Any] | None]:
    """Each new MR's reusable Draft MR, if any, by (project, source branch).

    Keyed by project too: every repository of a change set uses the same branch name.
    """
    return {
        (mr["projectId"], mr["sourceBranch"]): _preflight_mr(api, mr, me, log) for mr in mrs
    }


def execute(p: dict[str, Any], root: Path, api: Api) -> dict[str, Any]:
    key = p["publicationKey"]
    log = read_log(root)
    done = [e for e in log if e.get("kind") == "done" and e.get("key") == key]
    if done:
        return {**done[-1]["result"], "repeat": True}
    api = WriteGuard(api, p)
    me = api("GET", "/user", None)["id"]
    reuse = preflight_new_mrs(api, p["mergeRequests"], me, log)
    continued = [
        _preflight_continued(api, c, me) for c in p.get("continuedMergeRequests", [])
    ]
    note = p["note"]
    marker = reply_marker("complete", p["sourceKey"])
    path = notes_path(note)
    # Looked up before any write, so a too-long thread refuses with nothing written.
    found = answered(api, path, p["sourceKey"], me)
    # The publication's own key, before the source bot's marker (which must stay
    # last): a retry finds its own note, also when the journal tail was lost.
    own = f"<!-- khr-publish:{key} -->"
    ours = found is not None and (
        any(e.get("kind") == "note-intent" and e.get("key") == key for e in log)
        or (found[0] == "complete" and found[1].endswith(f"{own}\n{marker}"))
    )
    if found is not None and not ours:
        # The request already has its terminal reply (the source bot's, or another
        # package's): it is answered, so nothing is written for it.
        log_final(root, note, found[0])
        raise PublishError(
            f"the request already has a {found[0]} reply on GitLab; nothing is written"
        )
    already = found is not None
    for push in p["pushes"]:
        _push(root, key, push, api)
    links = continued + [
        _ensure_mr(root, key, api, mr, reuse[(mr["projectId"], mr["sourceBranch"])])
        for mr in p["mergeRequests"]
    ]
    if not already:
        body = (
            note["body"].rstrip()
            + "\n\n**Draft merge requests:**\n"
            + "".join(f"- {link['webUrl']}\n" for link in links)
            + "\n"
            + own
            + "\n"
            + marker
            + "\n"
        )
        append_log(root, {"kind": "note-intent", "key": key})
        api("POST", path, {"body": body})
    log_final(root, note, "complete")
    result = {"mergeRequests": links, "noted": True, **mark_todo(api, root, key, note)}
    append_log(
        root,
        {
            "kind": "done",
            "key": key,
            "packageSha256": p["packageSha256"],
            "result": result,
        },
    )
    return result


#: The source bot's word for a job's final state, by outcome status: its reply
#: kind (``khrjob.REPLY_KIND``). The status note (``status_note.py``) shows it
#: once the final reply is on GitLab.
FINAL_STATE = REPLY_KIND


def log_final(root: Path, note: dict[str, Any], state: str) -> None:
    """Journal that a request's terminal reply is on GitLab, and its final state.

    ``reply.py`` reads it: an acknowledgement queued for the same request is not
    posted after the final reply ("final reply covers it"), and the request's
    status note moves to ``state`` (one of the ``FINAL_STATE`` words).
    """
    if note.get("noteId") is not None:
        append_log(
            root,
            {
                "kind": "final",
                "projectId": note["projectId"],
                "noteId": note["noteId"],
                "state": state,
            },
        )


def final_posted(log: list[dict[str, Any]], project_id: int, note_id: int) -> bool:
    return any(
        e.get("kind") == "final"
        and e.get("projectId") == project_id
        and e.get("noteId") == note_id
        for e in log
    )


def completed(root: Path, package_sha: str) -> dict[str, Any] | None:
    """The recorded result of this exact package's completed publication, if any.

    Checked before verification: a continued MR may be merged or its branch
    deleted after a publication, and the same package must then report its
    recorded result, not a refusal.
    """
    done = [
        e
        for e in read_log(root)
        if e.get("kind") == "done" and e.get("packageSha256") == package_sha.lower()
    ]
    return {**done[-1]["result"], "repeat": True} if done else None


# --- reply: a job that ended without a publish ----------------------------------

_TERMINAL_MARKER = re.compile(
    rf"<!-- khrbot:({'|'.join(TERMINAL_KINDS)}):([A-Za-z0-9._:-]+) -->"
)

REPLY_STATUSES = ("rejected", "blocked", "no-change", "complete-with-incidents")


def verify_reply(
    package: Path,
    expected_sha: str,
    manifest: dict[str, Any],
    work: Path,
    root: Path,
    api: Api,
) -> dict[str, Any]:
    """Check a reply package: no bundles, a reply status, the note as posted, its target."""
    if manifest.get("schema") != 1:
        raise PublishError("unsupported manifest schema")
    members = extract(read_package(package, expected_sha), work)
    if any(n.endswith(".bundle") for n in members):
        raise PublishError("a reply package holds no bundles")
    outcome = _json(members, "outcome.json")
    _check_job(outcome)
    status = outcome.get("status")
    if status not in REPLY_STATUSES:
        raise PublishError(f"outcome status {status!r} is not a reply status")
    request = _json(members, "request.json")
    kind, pid, iid, nid = note_target(request)
    try:
        note_text = members["note.md"].decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PublishError("note.md is not UTF-8") from exc
    try:
        header = reply_header(request, status)  # the source bot's first line
    except JobError as exc:
        raise PublishError(f"no job line for the request: {exc}") from None
    body = safe_note(note_text)
    if body.split("\n", 1)[0] != header:
        raise PublishError("note.md does not state the outcome status")
    _refuse_writing(note_findings(load_ste_checker(), "note.md", body, header=header))
    me = api("GET", "/user", None)["id"]
    # A reply goes where the request was made, a person's MR too: its trigger
    # note must be there. Without a note id, only an MR the bot account owns.
    check_note_target(
        api,
        manifest,
        read_log(root),
        kind,
        pid,
        iid,
        own_mr=nid is None,
        note_id=nid,
        me=me,
    )
    note = resolve_discussion(
        api,
        {
            "projectId": pid,
            "kind": kind,
            "iid": iid,
            **({"noteId": nid} if nid is not None else {}),
            **_disc(_json(members, "request.json")),
        },
    )
    key = hashlib.sha256(
        json.dumps({"reply": outcome["job"], "note": [pid, kind, iid]}).encode()
    ).hexdigest()[:32]
    return {
        "schema": 1,
        "packageSha256": expected_sha.lower(),
        "replyKey": key,
        "job": outcome["job"],
        "outcomeStatus": status,
        "replyKind": REPLY_KIND[status],
        "sourceKey": note_source_key(manifest, note),
        "note": {**note, "body": body},
    }


def post_reply(
    root: Path, api: Api, key: str, note: dict[str, Any], marker: str
) -> dict[str, Any]:
    """Post ``note["body"]`` plus ``marker`` once, then mark the request's to-do done.

    A terminal source-bot marker (``<!-- khrbot:complete|failed|rejected:<key>
    -->``) is posted only when the thread has no terminal reply for that key yet,
    of any kind and from either bot (``answered``); one that is there is the
    request's answer (``answeredAs``), and nothing is posted.
    """
    log = read_log(root)
    done = [e for e in log if e.get("kind") == "reply-done" and e.get("key") == key]
    if done:
        return {**done[-1]["result"], "repeat": True}
    if note.get("discussionId") is None:
        note = resolve_discussion(WriteGuard(api), note)  # reads only
    guard = WriteGuard(api, {"mergeRequests": [], "pushes": [], "note": note})
    me = guard("GET", "/user", None)["id"]
    path = notes_path(note)
    m = _TERMINAL_MARKER.fullmatch(marker)
    hit = answered(guard, path, m.group(2), me) if m else None
    found = hit[0] if hit is not None else None
    already = found is not None or noted(guard, path, marker, me)
    if not already:
        append_log(root, {"kind": "reply-intent", "key": key})
        guard("POST", path, {"body": note["body"].rstrip() + "\n\n" + marker + "\n"})
    result = {
        "noted": True,
        "repeatNote": already,
        **({"answeredAs": found} if found is not None else {}),
        **mark_todo(guard, root, key, note),
    }
    append_log(root, {"kind": "reply-done", "key": key, "result": result})
    return result


# --- CLI -------------------------------------------------------------------------


def run(
    args: argparse.Namespace,
    api: Api | None = None,
    manifest_path: str = DEFAULT_MANIFEST,
) -> dict[str, Any]:
    manifest = read_json(Path(manifest_path))
    root = Path(manifest.get("publishRoot", DEFAULT_ROOT))
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not re.fullmatch(r"[0-9a-fA-F]{64}", args.sha256):
        raise PublishError("--sha256 must be 64 hex digits")
    api = api or gitlab_api(manifest["gitlabUrl"])
    lock = os.open(root / ".lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        (root / "tmp").mkdir(exist_ok=True, mode=0o700)
        if args.execute and manifest.get("publishEnabled") is True:
            done = completed(root, args.sha256)
            if done is not None:
                return {
                    "packageSha256": args.sha256.lower(),
                    "status": "published",
                    "published": True,
                    **done,
                }
        meta = root / "jobs" / args.sha256.lower()[:16]
        meta.mkdir(parents=True, exist_ok=True, mode=0o700)
        # Extracted bundles and the quarantine repositories live only for this
        # run (through execution, which pushes from the quarantine). Nothing
        # large outlives it, and nothing untrusted reaches the cache.
        with tempfile.TemporaryDirectory(dir=root / "tmp") as tmp:
            verified, note_text = verify(
                Path(args.package),
                args.sha256,
                manifest,
                Path(tmp),
                root,
                WriteGuard(api),  # reads only
            )
            write_json(meta / "verified.json", verified)
            p = plan(verified, note_text, meta)
            summary: dict[str, Any] = {
                "job": verified["job"],
                "packageSha256": verified["packageSha256"],
                "repositories": [
                    {
                        "projectPath": r["projectPath"],
                        "topicBranch": r["topicBranch"],
                        "commits": r["commits"],
                    }
                    for r in verified["repositories"]
                ],
            }
            if not args.execute:
                return {**summary, "status": "verified", "published": False}
            if manifest.get("publishEnabled") is not True:
                return {
                    **summary,
                    "status": "verified",
                    "published": False,
                    "reason": "publishing is not enabled on this install",
                }
            return {
                **summary,
                "status": "published",
                "published": True,
                **execute(p, root, api),
            }
    finally:
        os.close(lock)


def run_reply(
    args: argparse.Namespace,
    api: Api | None = None,
    manifest_path: str = DEFAULT_MANIFEST,
) -> dict[str, Any]:
    manifest = read_json(Path(manifest_path))
    root = Path(manifest.get("publishRoot", DEFAULT_ROOT))
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not re.fullmatch(r"[0-9a-fA-F]{64}", args.sha256):
        raise PublishError("--sha256 must be 64 hex digits")
    api = api or gitlab_api(manifest["gitlabUrl"])
    lock = os.open(root / ".lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        (root / "tmp").mkdir(exist_ok=True, mode=0o700)
        with tempfile.TemporaryDirectory(dir=root / "tmp") as tmp:
            v = verify_reply(
                Path(args.package),
                args.sha256,
                manifest,
                Path(tmp),
                root,
                WriteGuard(api),
            )
        summary = {
            "job": v["job"],
            "outcomeStatus": v["outcomeStatus"],
            "packageSha256": v["packageSha256"],
        }
        if not args.execute:
            return {**summary, "status": "verified", "replied": False}
        if manifest.get("publishEnabled") is not True:
            return {
                **summary,
                "status": "verified",
                "replied": False,
                "reason": "publishing is not enabled on this install",
            }
        marker = reply_marker(v["replyKind"], v["sourceKey"])
        result = post_reply(root, api, v["replyKey"], v["note"], marker)
        # The status note shows the answer on GitLab: an earlier one's, if any.
        log_final(root, v["note"], result.get("answeredAs") or v["replyKind"])
        return {**summary, "status": "replied", "replied": True, **result}
    finally:
        os.close(lock)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--package", required=True)
    r.add_argument("--sha256", required=True)
    r.add_argument("--execute", action="store_true")
    rr = sub.add_parser("reply")
    rr.add_argument("--package", required=True)
    rr.add_argument("--sha256", required=True)
    rr.add_argument("--execute", action="store_true")
    args = ap.parse_args(argv)
    try:
        result = run(args) if args.cmd == "run" else run_reply(args)
    except (
        PublishError,
        JobError,
        OSError,
        KeyError,
        ValueError,
        TypeError,
        tarfile.TarError,
    ) as exc:
        print(
            "KHR_PUBLISH=" + json.dumps({"status": "refused", "error": str(exc)[:500]})
        )
        return 2
    print("KHR_PUBLISH=" + json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
