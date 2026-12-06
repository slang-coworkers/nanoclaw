"""Write job inputs into the agent-writable jobs directory without following links.

The jobs directory sits inside the agent group's workspace, which the agent can
write. So the agent can plant a symlink where the host is about to write. Every
write here goes through directory file descriptors:

- the walk starts at a trusted anchor: the agent group's folder. Its parent
  (``groups/``) is host-owned and not mounted into any container, so the agent
  cannot replace the anchor. The parent is opened by path and must be owned by
  the host user; the anchor is opened from it with ``O_NOFOLLOW``;
- every component below the anchor (for example ``incoming/jobs/<job>``) is
  opened relative to its parent with ``O_DIRECTORY | O_NOFOLLOW`` and must be
  owned by the host user. Nothing below the anchor is ever resolved by path;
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


def _check_name(name: str) -> None:
    if not name or name in (".", "..") or os.sep in name:
        raise UnsafePath("bad staging path component")


def _open_anchor(anchor: Path, uid: int) -> int:
    """Open the anchor: its host-owned parent by path, then the anchor itself."""
    if not anchor.is_absolute():
        raise UnsafePath("the staging anchor must be absolute")
    _check_name(anchor.name)
    parent = os.open(anchor.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        _check_owner(parent, uid, "the anchor's parent")
        return _open_dir(anchor.name, parent, uid, create=False)
    finally:
        os.close(parent)


def check_anchor(anchor: Path, uid: int | None = None) -> None:
    """Raise ``UnsafePath`` unless the anchor and its parent are host-owned dirs."""
    try:
        os.close(_open_anchor(anchor, os.getuid() if uid is None else uid))
    except FileNotFoundError:
        raise UnsafePath("the staging anchor does not exist") from None


@contextmanager
def job_dir(
    anchor: Path,
    parts: tuple[str, ...],
    job: str,
    uid: int | None = None,
    create: bool = True,
) -> Iterator[int]:
    """Yield a descriptor for ``<anchor>/<parts...>/<job>``, walked safely."""
    uid = os.getuid() if uid is None else uid
    for name in (*parts, job):
        _check_name(name)
    fds = [_open_anchor(anchor, uid)]
    try:
        for name in (*parts, job):
            fds.append(_open_dir(name, fds[-1], uid, create))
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
    anchor: Path,
    parts: tuple[str, ...],
    job: str,
    files: dict[str, str],
    uid: int | None = None,
) -> None:
    """Write every job file. Refuses a job that already holds the marker."""
    with job_dir(anchor, parts, job, uid) as fd:
        if has_marker(fd):
            raise AlreadyStaged("job already staged")
        for name, content in files.items():
            write_at(fd, name, content)


def mark_injected(
    anchor: Path, parts: tuple[str, ...], job: str, stamp: str, uid: int | None = None
) -> None:
    with job_dir(anchor, parts, job, uid, create=False) as fd:
        write_at(fd, MARKER, stamp + "\n")
