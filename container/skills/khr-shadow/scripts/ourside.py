"""Our side of a pair: the local job directories (and, optionally, intake's state).

Read-only throughout. The jobs directory is inside the agent's workspace, so
every file is opened with ``O_NOFOLLOW``, must be a regular file and is size
capped. A job directory is ``p<project>-<i|m><iid>-n<note>``, and its
``request.json`` must name the same request.

Our diff per changed repository is ``git diff <base> <head>``, computed in a
fresh temporary bare repository: the job's bundle (``result/<repo>.bundle``,
which holds the new commits) is unbundled into it, with the install's
repository cache (``<repoCacheDir>/<repo>``, which holds the base) as an
object alternate. Nothing is fetched and the cache is never written. When the
cache or bundle is missing, the job's ``result/<repo>.patch`` is parsed
instead (``diffSource: patch``). The temporary repository has no work tree, no
attributes and no hooks, and diff runs with ``--no-ext-diff --no-textconv``.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import stat
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from diffnorm import FileChange, parse_git_diff
from markers import tests_category

JOB_DIR = re.compile(r"p(?P<pid>[0-9]+)-(?P<k>[im])(?P<iid>[0-9]+)-n(?P<note>[0-9]+)")
MAX_JSON = 8 * 1024 * 1024
CHANGED = frozenset({"complete", "complete-with-incidents"})
_SHA = re.compile(r"[0-9a-f]{40}([0-9a-f]{24})?")


class UnsafeFile(OSError):
    pass


def read_regular(path: Path, limit: int) -> bytes:
    """Read a regular file without following a symlink, refusing one over ``limit`` bytes."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0))
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise UnsafeFile(f"{path.name} is not a regular file")
        if st.st_size > limit:
            raise UnsafeFile(f"{path.name} is larger than {limit} bytes")
        chunks, left = [], limit + 1
        while left > 0:
            chunk = os.read(fd, min(left, 1 << 20))
            if not chunk:
                break
            chunks.append(chunk)
            left -= len(chunk)
        data = b"".join(chunks)
        if len(data) > limit:
            raise UnsafeFile(f"{path.name} is larger than {limit} bytes")
        return data
    finally:
        os.close(fd)


def copy_regular(src: Path, dest: Path) -> None:
    """Copy a regular file through a descriptor opened without following a symlink."""
    fd = os.open(src, os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0))
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise UnsafeFile(f"{src.name} is not a regular file")
        with open(dest, "xb") as out:
            while chunk := os.read(fd, 1 << 20):
                out.write(chunk)
    finally:
        os.close(fd)


def read_json(path: Path) -> Any:
    return json.loads(read_regular(path, MAX_JSON).decode("utf-8"))


def _is_plain_dir(path: Path) -> bool:
    try:
        return stat.S_ISDIR(os.lstat(path).st_mode)
    except OSError:
        return False


def git_env() -> dict[str, str]:
    env = {
        **os.environ,
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_ASKPASS": "/bin/false",
        "GIT_ALLOW_PROTOCOL": "file",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_ATTR_NOSYSTEM": "1",
    }
    n = int(env.get("GIT_CONFIG_COUNT", "0") or "0")
    for key, value in (
        ("core.hooksPath", "/dev/null"),
        ("core.fsmonitor", "false"),
        ("core.quotePath", "false"),
        ("credential.helper", ""),
        ("diff.renames", "false"),
    ):
        env[f"GIT_CONFIG_KEY_{n}"] = key
        env[f"GIT_CONFIG_VALUE_{n}"] = value
        n += 1
    env["GIT_CONFIG_COUNT"] = str(n)
    return env


def _git(repo: Path, *args: str, timeout: float = 300) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        env=git_env(),
        timeout=timeout,
        check=False,
    )
    if result.returncode != 0:
        raise OSError(f"git {args[0]} failed with exit {result.returncode}")
    return result.stdout.decode("utf-8", "replace")


def _objects_dir(cache: Path) -> Path | None:
    for candidate in (cache / "objects", cache / ".git" / "objects"):
        if _is_plain_dir(candidate):
            return candidate
    return None


def diff_from_bundle(
    bundle: Path, cache: Path, base: str, head: str, limit: int
) -> dict[str, FileChange]:
    objects = _objects_dir(cache)
    if objects is None:
        raise OSError("no repository cache")
    tmp = Path(tempfile.mkdtemp(prefix="khr-shadow-"))
    try:
        copy = tmp / "job.bundle"
        copy_regular(bundle, copy)  # git reads our copy, never the agent's path
        repo = tmp / "r.git"
        subprocess.run(
            ["git", "init", "--bare", "--quiet", str(repo)],
            env=git_env(),
            check=True,
            capture_output=True,
        )
        (repo / "objects" / "info" / "alternates").write_text(
            str(objects.resolve()) + "\n", encoding="utf-8"
        )
        _git(repo, "bundle", "unbundle", str(copy))
        _git(repo, "cat-file", "-e", f"{head}^{{commit}}")
        text = _git(
            repo,
            "diff",
            "--no-ext-diff",
            "--no-textconv",
            "--no-color",
            "--no-renames",
            "-U0",
            base,
            head,
            "--",
        )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if len(text.encode("utf-8")) > limit:
        raise OSError("diff larger than maxDiffBytes")
    return parse_git_diff(text)


def diff_from_patch(patch: Path, limit: int) -> dict[str, FileChange]:
    return parse_git_diff(read_regular(patch, limit).decode("utf-8", "replace"))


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


def load_job(
    job_dir: Path, cache_dir: Path | None, max_diff_bytes: int
) -> tuple[tuple[int, int], dict[str, Any]] | None:
    m = JOB_DIR.fullmatch(job_dir.name)
    if not m or not _is_plain_dir(job_dir):
        return None
    request = read_json(job_dir / "request.json")
    kind = "issue" if m.group("k") == "i" else "mr"
    expect = (int(m.group("pid")), kind, int(m.group("iid")), int(m.group("note")))
    got = (
        request.get("project_id"),
        request.get("kind"),
        request.get("iid"),
        request.get("note_id"),
    )
    if got != expect:
        raise UnsafeFile("request.json does not match the job directory name")
    pid, _, iid, note = expect
    side: dict[str, Any] = {
        "state": "pending",
        "job": job_dir.name,
        "thread": thread_of(pid, kind, iid),
        "noteCreatedAt": request.get("note_created_at"),
        "rawStatus": "running",
        "outcome": None,
        "reason": None,
        "repos": {},
        "diffSource": {},
        "tests": None,
        "note": None,
    }
    try:
        outcome = read_json(job_dir / "outcome.json")
    except FileNotFoundError:
        return (pid, note), side
    side["state"] = "final"
    side["rawStatus"] = str(outcome.get("status") or "")
    side["outcome"] = _outcome_category(outcome)
    side["tests"] = tests_category(
        [str(t.get("result") or "") for t in outcome.get("tests") or []]
    )
    try:
        side["note"] = read_regular(job_dir / "result" / "note.md", 1 << 20).decode(
            "utf-8", "replace"
        )
    except OSError:
        side["note"] = str(outcome.get("reply") or "")
    if side["outcome"] != "changed":
        return (pid, note), side
    for repo in outcome.get("repositories") or []:
        if not repo.get("changed"):
            continue
        name, base, head = str(repo["name"]), str(repo["base"]), str(repo["head"])
        if not re.fullmatch(r"[A-Za-z0-9._-]+", name) or name.startswith("."):
            raise UnsafeFile("bad repository name in outcome.json")
        if not (_SHA.fullmatch(base) and _SHA.fullmatch(head)):
            raise UnsafeFile("bad commit id in outcome.json")
        key = str(repo.get("projectPath") or name).lower()
        result = job_dir / "result"
        try:
            if cache_dir is None:
                raise OSError("no repoCacheDir")
            files = diff_from_bundle(
                result / f"{name}.bundle", cache_dir / name, base, head, max_diff_bytes
            )
            source = "bundle"
        except (OSError, subprocess.SubprocessError):
            try:
                files = diff_from_patch(result / f"{name}.patch", max_diff_bytes)
                source = "patch"
            except OSError:
                files, source = {}, "unavailable"
        side["repos"][key] = {p: c.to_json() for p, c in sorted(files.items())}
        side["diffSource"][key] = source
    return (pid, note), side


def scan_jobs(
    jobs_dir: Path, cache_dir: Path | None, max_diff_bytes: int, log
) -> dict[tuple[int, int], dict[str, Any]]:
    out: dict[tuple[int, int], dict[str, Any]] = {}
    try:
        names = sorted(os.listdir(jobs_dir))
    except FileNotFoundError:
        return out
    for name in names:
        try:
            loaded = load_job(jobs_dir / name, cache_dir, max_diff_bytes)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            log("job-skipped", job=name, reason=type(exc).__name__)
            continue
        if loaded:
            key, side = loaded
            out[key] = side
    return out


INTAKE_FINAL = {
    "rejected": "rejected",
    "superseded": "superseded",
    "dismissed": "superseded",
}
INTAKE_PENDING = frozenset({"intent", "injected", "needs-operator"})


def scan_intake(state_dir: Path) -> dict[tuple[int, int], dict[str, Any]]:
    """Requests intake decided itself (rejected, superseded) or holds, read with mode=ro."""
    path = state_dir / "intake.sqlite3"
    if not path.is_file():
        return {}
    uri = "file:" + str(path.resolve()) + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    try:
        rows = con.execute(
            "SELECT project_id, note_id, noteable_type, noteable_iid, status, reason "
            "FROM requests ORDER BY project_id, note_id"
        ).fetchall()
    finally:
        con.close()
    out: dict[tuple[int, int], dict[str, Any]] = {}
    for pid, note, ntype, iid, status, reason in rows:
        if status not in INTAKE_FINAL and status not in INTAKE_PENDING:
            continue  # handover-* rows belong to the source bot's own history
        final = status in INTAKE_FINAL
        out[(int(pid), int(note))] = {
            "state": "final" if final else "pending",
            "job": None,
            "thread": thread_of(
                int(pid), "issue" if ntype == "Issue" else "mr", int(iid)
            ),
            "noteCreatedAt": None,
            "rawStatus": f"intake:{status}",
            "outcome": INTAKE_FINAL.get(status),
            "reason": reason if final else None,
            "repos": {},
            "diffSource": {},
            "tests": None,
            "note": None,
        }
    return out
