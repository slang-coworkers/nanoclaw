"""Write job inputs into the agent-writable jobs directory without following links.

The jobs directory sits inside the agent group's workspace, which the agent can
write. So the agent can plant a symlink where the host is about to write. Every
write here goes through directory file descriptors:

- the walk starts at a trusted root: the jobs directory's parent, given as a
  fully resolved path and owned by the host user;
- each lower component is opened relative to its parent with
  ``O_DIRECTORY | O_NOFOLLOW`` and must be owned by the host user;
- a file is written to a fresh temporary name with
  ``O_CREAT | O_EXCL | O_NOFOLLOW``, then renamed over the target, both relative
  to the directory descriptor. A rename replaces a planted symlink itself; it
  never writes through it.

``UnsafePath`` means a component is a symlink, not a directory, or not owned by
the host user. Nothing is written through it.
"""

from __future__ import annotations

import errno
import os
import secrets
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

MARKER = ".injected"
FILE_MODE = 0o640
DIR_MODE = 0o750


class UnsafePath(OSError):
    """A path component is a symlink, not a directory, or has the wrong owner."""


class AlreadyStaged(UnsafePath):
    """The job directory already holds the injection marker."""


def _check_owner(fd: int, uid: int, what: str) -> None:
    if os.fstat(fd).st_uid != uid:
        raise UnsafePath(f"{what} is not owned by the host user")


def _open_dir(name: str, dir_fd: int, uid: int, create: bool) -> int:
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    try:
        fd = os.open(name, flags, dir_fd=dir_fd)
    except FileNotFoundError:
        if not create:
            raise
        os.mkdir(name, DIR_MODE, dir_fd=dir_fd)
        fd = os.open(name, flags, dir_fd=dir_fd)
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.ENOTDIR, errno.EMLINK):
            raise UnsafePath(f"{name} is a symlink or not a directory") from None
        raise
    try:
        _check_owner(fd, uid, name)
    except BaseException:
        os.close(fd)
        raise
    return fd


@contextmanager
def job_dir(
    root: Path, jobs_name: str, job: str, uid: int | None = None, create: bool = True
) -> Iterator[int]:
    """Yield a descriptor for ``<root>/<jobs_name>/<job>``, walked safely."""
    uid = os.getuid() if uid is None else uid
    if not root.is_absolute() or os.sep in jobs_name or os.sep in job:
        raise UnsafePath("bad staging path")
    root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    fds = [root_fd]
    try:
        _check_owner(root_fd, uid, "the jobs root")
        fds.append(_open_dir(jobs_name, root_fd, uid, create))
        fds.append(_open_dir(job, fds[-1], uid, create))
        yield fds[-1]
    finally:
        for fd in reversed(fds):
            os.close(fd)


def write_at(dir_fd: int, name: str, content: str, mode: int = FILE_MODE) -> None:
    """Write ``name`` in the directory by temp file plus rename, never following links."""
    if "/" in name or name in ("", ".", ".."):
        raise UnsafePath("bad file name")
    tmp = f".{name}.{secrets.token_hex(8)}.tmp"
    fd = os.open(
        tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode, dir_fd=dir_fd
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            os.fchmod(fh.fileno(), mode)
            os.fsync(fh.fileno())
        os.replace(tmp, name, src_dir_fd=dir_fd, dst_dir_fd=dir_fd)
    except BaseException:
        try:
            os.unlink(tmp, dir_fd=dir_fd)
        except OSError:
            pass
        raise


def has_marker(dir_fd: int) -> bool:
    try:
        os.stat(MARKER, dir_fd=dir_fd, follow_symlinks=False)
    except FileNotFoundError:
        return False
    return True


def stage(
    root: Path, jobs_name: str, job: str, files: dict[str, str], uid: int | None = None
) -> None:
    """Write every job file. Refuses a job that already holds the marker."""
    with job_dir(root, jobs_name, job, uid) as fd:
        if has_marker(fd):
            raise AlreadyStaged("job already staged")
        for name, content in files.items():
            write_at(fd, name, content)


def mark_injected(
    root: Path, jobs_name: str, job: str, stamp: str, uid: int | None = None
) -> None:
    with job_dir(root, jobs_name, job, uid, create=False) as fd:
        write_at(fd, MARKER, stamp + "\n")
