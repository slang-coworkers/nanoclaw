"""Diff parsing and the substance-only normalization behind the shadow comparison.

Both sides end up as one shape, ``{repo: {path: FileChange}}``, where a
``FileChange`` holds the removed and added lines of one file. Our side comes
from ``git diff`` output, the source bot's side from GitLab's per-file diff
entries. Then each file is reduced to its *net* change:

- **Prose files** (``proseExtensions``, asciidoc by default) are compared as word
  multisets. The removed and added lines are joined and split on whitespace, so
  a re-wrapped paragraph or a changed indent gives the same words, and words
  that only moved between lines cancel out.
- **Other files** are compared as line multisets, each line with all whitespace
  removed. A whitespace-only change cancels out.

The net change is ``added - removed`` and ``removed - added`` (multiset
difference). A file whose net change is empty changed only whitespace or
wrapping and does not count as touched. Vulkan identifiers are read from the
net change only. Word order inside a file is not compared; the similarity
score and, for undecided pairs, the judge cover that.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field

# vkCmdFoo, VkBarInfo, PFN_vkFoo, VK_EXT_foo / VK_STRUCTURE_TYPE_..., VUID-...
IDENTIFIER = re.compile(
    r"(?<![A-Za-z0-9_])(?:VUID-[A-Za-z0-9_-]*[A-Za-z0-9_]"
    r"|PFN_vk[A-Za-z0-9_]+|vk[A-Z][A-Za-z0-9_]*|Vk[A-Z][A-Za-z0-9_]*"
    r"|VK_[A-Za-z0-9_]+)"
)
_WS = re.compile(r"\s+")


@dataclass
class FileChange:
    added: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    opaque: bool = False  # binary, too large or collapsed: the lines are unknown

    def to_json(self) -> dict:
        return {"added": self.added, "removed": self.removed, "opaque": self.opaque}

    @staticmethod
    def from_json(data: dict) -> FileChange:
        return FileChange(
            list(data.get("added") or []),
            list(data.get("removed") or []),
            bool(data.get("opaque")),
        )


def parse_hunks(text: str) -> FileChange:
    """One file's hunks (GitLab's ``diff`` field): ``@@`` headers and +/-/space lines."""
    change = FileChange()
    in_hunk = False
    for line in text.splitlines():
        if line.startswith("@@"):
            in_hunk = True
        elif not in_hunk or line.startswith("\\"):
            continue
        elif line.startswith("+"):
            change.added.append(line[1:])
        elif line.startswith("-"):
            change.removed.append(line[1:])
    return change


def _header_path(line: str, prefix: str) -> str | None:
    rest = line[len(prefix) :].rstrip("\t")
    if rest == "/dev/null":
        return None
    if rest.startswith('"') and rest.endswith('"'):
        rest = rest[1:-1].encode("latin-1", "backslashreplace").decode("unicode_escape")
    return rest[2:] if rest[:2] in ("a/", "b/") else rest


def parse_git_diff(text: str) -> dict[str, FileChange]:
    """``git diff`` output (several files) into ``{path: FileChange}``."""
    files: dict[str, FileChange] = {}
    current: FileChange | None = None
    old = new = None
    in_hunk = False
    fallback = None

    def close() -> None:
        path = new or old or fallback
        if current is not None and path:
            prev = files.get(path)
            if prev is None:
                files[path] = current
            else:
                prev.added += current.added
                prev.removed += current.removed
                prev.opaque = prev.opaque or current.opaque

    for line in text.splitlines():
        if line.startswith("diff --git "):
            close()
            current, old, new, in_hunk = FileChange(), None, None, False
            parts = line[len("diff --git ") :].split(" b/", 1)
            fallback = parts[1] if len(parts) == 2 else None
            continue
        if current is None:
            continue
        if not in_hunk:
            if line.startswith("--- "):
                old = _header_path(line, "--- ")
            elif line.startswith("+++ "):
                new = _header_path(line, "+++ ")
            elif line.startswith(("Binary files ", "GIT binary patch")):
                current.opaque = True
            elif line.startswith("@@"):
                in_hunk = True
            continue
        if line.startswith("@@"):
            continue
        if line.startswith("+"):
            current.added.append(line[1:])
        elif line.startswith("-"):
            current.removed.append(line[1:])
    close()
    return files


def is_prose(path: str, prose_extensions: Iterable[str]) -> bool:
    lower = path.lower()
    return any(lower.endswith(ext.lower()) for ext in prose_extensions)


def _units(lines: list[str], prose: bool) -> Counter:
    if prose:
        return Counter(" ".join(lines).split())
    return Counter(u for u in (_WS.sub("", line) for line in lines) if u)


@dataclass
class NetChange:
    added: Counter
    removed: Counter
    opaque: bool

    @property
    def substantive(self) -> bool:
        return self.opaque or bool(self.added) or bool(self.removed)


def net_change(
    path: str, change: FileChange, prose_extensions: Iterable[str]
) -> NetChange:
    prose = is_prose(path, prose_extensions)
    added = _units(change.added, prose)
    removed = _units(change.removed, prose)
    return NetChange(added - removed, removed - added, change.opaque)


def identifiers(net: NetChange) -> set[str]:
    found: set[str] = set()
    for unit in list(net.added) + list(net.removed):
        found.update(IDENTIFIER.findall(unit))
    return found


@dataclass
class SideSummary:
    """The normalized view of one side's change set."""

    files: dict[
        tuple[str, str], NetChange
    ]  # (repo, path) -> net change; substantive only
    identifiers: set[str]
    opaque: bool


def summarize(
    repos: dict[str, dict[str, FileChange]], prose_extensions: Iterable[str]
) -> SideSummary:
    files: dict[tuple[str, str], NetChange] = {}
    idents: set[str] = set()
    opaque = False
    for repo in sorted(repos):
        for path in sorted(repos[repo]):
            net = net_change(path, repos[repo][path], prose_extensions)
            if not net.substantive:
                continue
            files[(repo, path)] = net
            idents |= identifiers(net)
            opaque = opaque or net.opaque
    return SideSummary(files, idents, opaque)


def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def similarity(a: SideSummary, b: SideSummary) -> float:
    """Weighted multiset overlap of the net changes: sum(min) / sum(max), 0..1."""
    shared = total = 0
    for key in set(a.files) | set(b.files):
        for direction in ("added", "removed"):
            ca = getattr(a.files[key], direction) if key in a.files else Counter()
            cb = getattr(b.files[key], direction) if key in b.files else Counter()
            for unit in set(ca) | set(cb):
                shared += min(ca[unit], cb[unit])
                total += max(ca[unit], cb[unit])
    return 1.0 if total == 0 else shared / total


def render(repos: dict[str, dict[str, FileChange]], limit: int) -> tuple[str, bool]:
    """A plain +/- listing for the judge prompt, capped at ``limit`` bytes."""
    out: list[str] = []
    size = 0
    for repo in sorted(repos):
        for path in sorted(repos[repo]):
            change = repos[repo][path]
            block = [
                f"### {repo}: {path}"
                + (" (binary or too large)" if change.opaque else "")
            ]
            block += [f"-{line}" for line in change.removed]
            block += [f"+{line}" for line in change.added]
            text = "\n".join(block) + "\n"
            if size + len(text.encode("utf-8")) > limit:
                out.append("[diff truncated]\n")
                return "".join(out), True
            out.append(text)
            size += len(text.encode("utf-8"))
    return "".join(out), False
