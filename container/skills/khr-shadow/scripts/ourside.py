"""Our side of a pair: the local job directories (and, optionally, intake's state).

Read-only throughout. The jobs directory and the repository cache are inside
the agent's workspace, so nothing below them is resolved by path:

- The **anchor** is the parent of ``jobsDir`` (the host-owned agent group
  folder) and the parent of ``repoCacheDir``, opened by path. Every component
  below it (``jobs``, ``<job>``, ``result``, ``<repo>``, ``objects``, …) is
  opened relative to its parent's descriptor with ``O_DIRECTORY | O_NOFOLLOW``.
- Every file is opened relative to its directory with ``O_NOFOLLOW |
  O_NONBLOCK`` (so a FIFO cannot block), must be a regular file by ``fstat``,
  and is size capped.

A job directory is ``p<project>-<i|m><iid>-n<note>``, and its ``request.json``
must name the same request.

**Our diff** per changed repository is ``git diff -U3 <base> <head>`` in a
fresh private bare repository. Its objects are a snapshot: the cache's packs,
indexes and loose objects are copied in through descriptors (regular files
with valid object names only, ``maxObjectBytes`` in all), and the job's bundle
is copied (``maxBundleBytes``) and unbundled. The cache's own config,
alternates and hooks are never used, and nothing is fetched. Git runs with no
attributes, ``--no-ext-diff --no-textconv --no-renames``, a timeout, and a
file-size limit on everything it writes, so its output stops at
``maxDiffBytes``. Without a usable cache, ``result/<repo>.patch`` is used, but
only for a single-commit change (a multi-commit patch is not ``base..head``),
and only as *unverified* evidence: nothing proves the patch holds every hunk
of ``base..head``, so such a repository is reported incomplete
(``unverified: ...``). A repository whose diff cannot be read completely is
reported *incomplete* and can never match; the judge may not call it the same.
"""

from __future__ import annotations

import json
import os
import re
import resource
import shutil
import sqlite3
import stat
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from diffnorm import parse_git_diff
from markers import tests_category

JOB_DIR = re.compile(r"p(?P<pid>[0-9]+)-(?P<k>[im])(?P<iid>[0-9]+)-n(?P<note>[0-9]+)")
MAX_JSON = 8 * 1024 * 1024
CHANGED = frozenset({"complete", "complete-with-incidents"})
_SHA = re.compile(r"[0-9a-f]{40}([0-9a-f]{24})?")
_PACK = re.compile(r"pack-[0-9a-f]{40,64}\.(pack|idx)")
_FANOUT = re.compile(r"[0-9a-f]{2}")
_LOOSE = re.compile(r"[0-9a-f]{38,62}")
_DIR = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
_FILE = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, "O_CLOEXEC", 0)


class UnsafeFile(OSError):
    pass


class Limits:
    def __init__(
        self,
        diff: int,
        bundle: int,
        objects: int,
        timeout: float = 600,
    ):
        self.diff, self.bundle, self.objects, self.timeout = (
            diff,
            bundle,
            objects,
            timeout,
        )


# --- descriptor-relative access ------------------------------------------------


def open_anchored(path: Path) -> int:
    """Open ``path``'s parent by path (the trusted anchor), then ``path`` without following it."""
    parent = os.open(
        path.parent, os.O_RDONLY | os.O_DIRECTORY | getattr(os, "O_CLOEXEC", 0)
    )
    try:
        return os.open(path.name, _DIR, dir_fd=parent)
    finally:
        os.close(parent)


def open_dir_at(dir_fd: int, name: str) -> int:
    if "/" in name or name in ("", ".", ".."):
        raise UnsafeFile("bad name")
    return os.open(name, _DIR, dir_fd=dir_fd)


def _open_file_at(dir_fd: int, name: str, limit: int) -> int:
    if "/" in name or name in ("", ".", ".."):
        raise UnsafeFile("bad name")
    fd = os.open(name, _FILE, dir_fd=dir_fd)
    st = os.fstat(fd)
    if not stat.S_ISREG(st.st_mode):
        os.close(fd)
        raise UnsafeFile(f"{name} is not a regular file")
    if st.st_size > limit:
        os.close(fd)
        raise UnsafeFile(f"{name} is larger than {limit} bytes")
    return fd


def read_at(dir_fd: int, name: str, limit: int) -> bytes:
    fd = _open_file_at(dir_fd, name, limit)
    try:
        chunks, total = [], 0
        while chunk := os.read(fd, 1 << 20):
            total += len(chunk)
            if total > limit:
                raise UnsafeFile(f"{name} grew past {limit} bytes")
            chunks.append(chunk)
        return b"".join(chunks)
    finally:
        os.close(fd)


def copy_at(dir_fd: int, name: str, dest: Path, limit: int) -> int:
    """Copy a regular file to a new ``dest``; returns the bytes copied."""
    fd = _open_file_at(dir_fd, name, limit)
    total = 0
    try:
        with open(dest, "xb") as out:
            while chunk := os.read(fd, 1 << 20):
                total += len(chunk)
                if total > limit:
                    raise UnsafeFile(f"{name} grew past {limit} bytes")
                out.write(chunk)
    finally:
        os.close(fd)
    return total


def read_json_at(dir_fd: int, name: str) -> Any:
    return json.loads(read_at(dir_fd, name, MAX_JSON).decode("utf-8"))


# --- git ------------------------------------------------------------------------


def git_env(tmp: Path) -> dict[str, str]:
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(tmp),
        "TMPDIR": str(tmp),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_ASKPASS": "/bin/false",
        "GIT_ALLOW_PROTOCOL": "file",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_ATTR_NOSYSTEM": "1",
    }
    for n, (key, value) in enumerate(
        (
            ("core.hooksPath", "/dev/null"),
            ("core.fsmonitor", "false"),
            ("core.quotePath", "false"),
            ("core.attributesFile", "/dev/null"),
            ("diff.renames", "false"),
        )
    ):
        env[f"GIT_CONFIG_KEY_{n}"] = key
        env[f"GIT_CONFIG_VALUE_{n}"] = value
    env["GIT_CONFIG_COUNT"] = "5"
    return env


def _run_git(
    tmp: Path,
    args: list[str],
    file_limit: int,
    timeout: float,
    stdout: Path | None = None,
) -> int:
    _, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
    cap = file_limit if hard == resource.RLIM_INFINITY else min(file_limit, hard)

    def limit() -> None:
        resource.setrlimit(resource.RLIMIT_FSIZE, (cap, hard))

    with open(stdout, "xb") if stdout else open(os.devnull, "wb") as out:
        return subprocess.run(
            ["git", *args],
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=subprocess.DEVNULL,
            env=git_env(tmp),
            cwd=tmp,
            timeout=timeout,
            preexec_fn=limit,
            check=False,
        ).returncode


def snapshot_objects(cache_fd: int, repo: str, dest: Path, budget: int) -> None:
    """Copy the cache's packs and loose objects into ``dest`` (an objects directory)."""
    repo_fd = open_dir_at(cache_fd, repo)
    try:
        try:
            objects_fd = open_dir_at(repo_fd, "objects")
        except OSError:
            git_fd = open_dir_at(repo_fd, ".git")
            try:
                objects_fd = open_dir_at(git_fd, "objects")
            finally:
                os.close(git_fd)
    finally:
        os.close(repo_fd)
    used = 0
    try:
        for name in sorted(os.listdir(objects_fd)):
            if name == "pack":
                sub, pattern, target = (
                    open_dir_at(objects_fd, name),
                    _PACK,
                    dest / "pack",
                )
            elif _FANOUT.fullmatch(name):
                sub, pattern, target = (
                    open_dir_at(objects_fd, name),
                    _LOOSE,
                    dest / name,
                )
            else:
                continue  # info/alternates, info/packs, anything else: never used
            try:
                target.mkdir(exist_ok=True)
                for leaf in sorted(os.listdir(sub)):
                    if pattern.fullmatch(leaf):
                        used += copy_at(sub, leaf, target / leaf, budget - used)
            finally:
                os.close(sub)
    finally:
        os.close(objects_fd)


def diff_from_bundle(
    result_fd: int,
    cache_fd: int,
    repo: str,
    base: str,
    head: str,
    lim: Limits,
    tmp_root: Path,
) -> tuple[dict, str | None]:
    tmp = Path(tempfile.mkdtemp(prefix="khr-shadow-git-", dir=tmp_root))
    try:
        bare = tmp / "r.git"
        if _run_git(
            tmp, ["init", "--bare", "--quiet", str(bare)], 1 << 20, lim.timeout
        ):
            raise OSError("git init failed")
        snapshot_objects(cache_fd, repo, bare / "objects", lim.objects)
        copy_at(result_fd, f"{repo}.bundle", tmp / "job.bundle", lim.bundle)
        args = ["-C", str(bare)]
        if _run_git(
            tmp,
            [*args, "bundle", "unbundle", str(tmp / "job.bundle")],
            lim.objects,
            lim.timeout,
        ):
            raise OSError("bundle does not apply to the cache")
        for sha in (base, head):
            if _run_git(
                tmp,
                [*args, "cat-file", "-e", f"{sha}^{{commit}}"],
                1 << 20,
                lim.timeout,
            ):
                raise OSError("commit missing")
        out = tmp / "diff.txt"
        code = _run_git(
            tmp,
            [
                *args,
                "diff",
                "--no-ext-diff",
                "--no-textconv",
                "--no-color",
                "--no-renames",
                "-U3",
                f"--output={out}",
                base,
                head,
                "--",
            ],
            lim.diff + 1,
            lim.timeout,
        )
        size = out.stat().st_size if out.exists() else 0
        if size > lim.diff or code in (-25, 128 + 25):
            return {}, "diff larger than maxDiffBytes"
        if code:
            raise OSError("git diff failed")
        files, problems = parse_git_diff(
            out.read_bytes()
        )  # split on LF, decoded strictly
        if problems:
            return {}, "git diff not fully understood: " + "; ".join(problems[:3])
        return {p: c.to_json() for p, c in sorted(files.items())}, None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def diff_from_patch(
    result_fd: int, repo: str, commits: int, limit: int
) -> tuple[dict, str | None]:
    if commits != 1:
        return {}, "no repository cache, and the patch has several commits"
    text = read_at(
        result_fd, f"{repo}.patch", limit
    )  # bytes: decoded per file, strictly
    cut = text.rfind(b"\n-- \n")
    if cut != -1:
        text = text[: cut + 1]  # drop the format-patch signature
    start = 0 if text.startswith(b"diff --git ") else text.find(b"\ndiff --git ") + 1
    if start == 0 and not text.startswith(b"diff --git "):
        return {}, "patch has no file blocks"
    files, problems = parse_git_diff(text[start:])  # the commit header comes first
    if problems:
        return {}, "patch not fully understood: " + "; ".join(problems[:3])
    return {p: c.to_json() for p, c in sorted(files.items())}, None


# --- jobs -------------------------------------------------------------------------


def _outcome_category(outcome: dict[str, Any]) -> str:
    status = str(outcome.get("status") or "")
    if status in CHANGED:
        changed = [r for r in outcome.get("repositories") or [] if r.get("changed")]
        return "changed" if changed else "no-change"
    if status == "no-change":
        return "no-change"
    return "failed"  # blocked, rejected by the finish step, or unknown


def thread_of(project_id: int, kind: str, iid: int) -> dict[str, Any]:
    return {"projectId": project_id, "kind": kind, "iid": iid}


def empty_side(job: str | None, thread: dict, raw: str) -> dict[str, Any]:
    return {
        "state": "pending",
        "job": job,
        "thread": thread,
        "noteCreatedAt": None,
        "rawStatus": raw,
        "outcome": None,
        "reason": None,
        "repos": {},
        "tests": None,
        "note": None,
    }


def load_job(
    jobs_fd: int, name: str, cache_fd: int | None, lim: Limits, tmp_root: Path
) -> tuple[tuple[int, int], dict[str, Any]] | None:
    m = JOB_DIR.fullmatch(name)
    if not m:
        return None
    job_fd = open_dir_at(jobs_fd, name)
    try:
        request = read_json_at(job_fd, "request.json")
        kind = "issue" if m.group("k") == "i" else "mr"
        expect = (int(m.group("pid")), kind, int(m.group("iid")), int(m.group("note")))
        got = tuple(request.get(k) for k in ("project_id", "kind", "iid", "note_id"))
        if got != expect:
            raise UnsafeFile("request.json does not match the job directory name")
        pid, _, iid, note = expect
        side = empty_side(name, thread_of(pid, kind, iid), "running")
        side["noteCreatedAt"] = request.get("note_created_at")
        try:
            outcome = read_json_at(job_fd, "outcome.json")
        except FileNotFoundError:
            return (pid, note), side
        side["state"] = "final"
        side["rawStatus"] = str(outcome.get("status") or "")
        side["outcome"] = _outcome_category(outcome)
        side["tests"] = tests_category(
            [str(t.get("result") or "") for t in outcome.get("tests") or []]
        )
        result_fd = open_dir_at(job_fd, "result")
        try:
            try:
                side["note"] = read_at(result_fd, "note.md", 1 << 20).decode(
                    "utf-8", "replace"
                )
            except FileNotFoundError:
                side["note"] = str(outcome.get("reply") or "")
            if side["outcome"] == "changed":
                side["repos"] = _our_repos(outcome, result_fd, cache_fd, lim, tmp_root)
        finally:
            os.close(result_fd)
        return (pid, note), side
    finally:
        os.close(job_fd)


def _our_repos(
    outcome: dict, result_fd: int, cache_fd: int | None, lim: Limits, tmp_root: Path
) -> dict[str, Any]:
    """Our changed repositories, keyed by canonical project path.

    Two entries with the same project path or the same local name would make
    one hide the other, so every such entry leaves that repository incomplete.
    """
    repos: dict[str, Any] = {}
    names: dict[str, str] = {}
    duplicated: set[str] = set()
    for repo in outcome.get("repositories") or []:
        if not repo.get("changed"):
            continue
        name, base, head = str(repo["name"]), str(repo["base"]), str(repo["head"])
        if not re.fullmatch(r"[A-Za-z0-9._-]+", name) or name.startswith("."):
            raise UnsafeFile("bad repository name in outcome.json")
        if not (_SHA.fullmatch(base) and _SHA.fullmatch(head)):
            raise UnsafeFile("bad commit id in outcome.json")
        key = str(repo.get("projectPath") or name).strip().strip("/").lower()
        if key in repos or name.lower() in names:
            duplicated |= {key, names.get(name.lower(), key)}
            continue
        names[name.lower()] = key
        entry: dict[str, Any] = {
            "base": base,
            "head": head,
            "source": None,
            "complete": False,
            "reason": None,
            "files": {},
        }
        try:
            if cache_fd is None:
                raise OSError("no repoCacheDir")
            files, reason = diff_from_bundle(
                result_fd, cache_fd, name, base, head, lim, tmp_root
            )
            entry["source"] = "bundle"
        except (OSError, subprocess.SubprocessError):
            try:
                files, reason = diff_from_patch(
                    result_fd, name, len(repo.get("commits") or []), lim.diff
                )
                entry["source"] = "patch"
            except OSError:
                files, reason = {}, "no readable bundle or patch"
                entry["source"] = "unavailable"
        if reason is None and entry["source"] == "patch":
            # A patch cannot be checked against base..head: a hunk or file
            # block cut off at a boundary leaves a well-formed, shorter diff.
            # Its files are kept for the report and the judge, but it never
            # decides anything.
            reason = "unverified: fallback patch, completeness cannot be checked"
            entry["unverified"] = True
        entry.update(files=files, reason=reason, complete=reason is None)
        repos[key] = entry
    for key in duplicated:
        entry = repos.get(key) or {
            "base": None,
            "head": None,
            "source": None,
            "files": {},
        }
        entry.update(
            complete=False,
            reason="outcome.json lists this repository more than once",
        )
        repos[key] = entry
    return dict(sorted(repos.items()))


def scan_jobs(
    jobs_dir: Path, cache_dir: Path | None, lim: Limits, tmp_root: Path, log
) -> tuple[dict[tuple[int, int], dict[str, Any]], dict[tuple[int, int], str]]:
    """Every job's side, and every job directory that was refused, by pair key.

    A refused job is returned explicitly (with the exception's type name), so
    the caller can invalidate what it collected from that job before.
    """
    out: dict[tuple[int, int], dict[str, Any]] = {}
    refused: dict[tuple[int, int], str] = {}
    try:
        jobs_fd = open_anchored(jobs_dir)
    except FileNotFoundError:
        return out, refused
    cache_fd = None
    try:
        if cache_dir is not None:
            try:
                cache_fd = open_anchored(cache_dir)
            except OSError:
                log("cache-unavailable")
        for name in sorted(os.listdir(jobs_fd)):
            try:
                loaded = load_job(jobs_fd, name, cache_fd, lim, tmp_root)
            except (OSError, ValueError, KeyError, TypeError) as exc:
                log("job-skipped", job=name[:80], reason=type(exc).__name__)
                m = JOB_DIR.fullmatch(name)
                if m:
                    refused[(int(m.group("pid")), int(m.group("note")))] = (
                        f"job refused ({type(exc).__name__})"
                    )
                continue
            if loaded:
                key, side = loaded
                out[key] = side
    finally:
        os.close(jobs_fd)
        if cache_fd is not None:
            os.close(cache_fd)
    return out, refused


INTAKE_FINAL = {
    "rejected": "rejected",
    "superseded": "superseded",
    "dismissed": "superseded",
}
INTAKE_PENDING = frozenset({"intent", "injected", "needs-operator"})


#: ``rawStatus`` of a job intake's watchdog gave up on (``khr-intake`` ``stalled_at``).
STALLED = "intake:stalled"


def scan_intake(state_dir: Path) -> dict[tuple[int, int], dict[str, Any]]:
    """Requests intake decided itself (rejected, superseded, stalled) or holds, read with mode=ro.

    A stalled job (intake's watchdog resumed it and then gave up) is final and
    ``failed``: in production its failure reply is the request's one answer, and
    a later finish of the job publishes nothing (``stalled_over``).
    """
    path = state_dir / "intake.sqlite3"
    if not path.is_file():
        return {}
    con = sqlite3.connect("file:" + str(path.resolve()) + "?mode=ro", uri=True)
    try:
        have = {r[1] for r in con.execute("PRAGMA table_info(requests)")}
        stalled_col = "stalled_at" if "stalled_at" in have else "NULL"
        rows = con.execute(
            "SELECT project_id, note_id, noteable_type, noteable_iid, status, reason, "
            f"{stalled_col} FROM requests ORDER BY project_id, note_id"
        ).fetchall()
    finally:
        con.close()
    out: dict[tuple[int, int], dict[str, Any]] = {}
    for pid, note, ntype, iid, status, reason, stalled_at in rows:
        if status not in INTAKE_FINAL and status not in INTAKE_PENDING:
            continue  # handover-* rows belong to the source bot's own history
        stalled = status == "injected" and stalled_at is not None
        side = empty_side(
            None,
            thread_of(int(pid), "issue" if ntype == "Issue" else "mr", int(iid)),
            STALLED if stalled else f"intake:{status}",
        )
        if status in INTAKE_FINAL:
            side.update(state="final", outcome=INTAKE_FINAL[status], reason=reason)
        elif stalled:
            side.update(state="final", outcome="failed", reason="stalled")
        out[(int(pid), int(note))] = side
    return out


def stalled_over(
    intake: dict[tuple[int, int], dict[str, Any]],
    jobs: dict[tuple[int, int], dict[str, Any]],
) -> dict[tuple[int, int], dict[str, Any]]:
    """Each stalled request's side, over its job's (kept for the job name).

    Stalled wins also over a job that finished later: on GitLab the failure
    reply is the answer, and that job's publication is refused.
    """
    out = {}
    for key, side in intake.items():
        if side["rawStatus"] != STALLED:
            continue
        job = jobs.get(key)
        out[key] = (
            side
            if job is None
            else {
                **job,
                "state": "final",
                "rawStatus": STALLED,
                "outcome": "failed",
                "reason": "stalled",
                "repos": {},
                "tests": None,
                "note": None,
            }
        )
    return out
