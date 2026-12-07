"""Diff parsing and the substance-only normalization behind the shadow comparison.

Both sides end up as one shape, ``{path: FileChange}`` per repository: the
file's operation (``added``, ``deleted``, ``modified``), its hunks (old start
line plus the ``' '``/``'-'``/``'+'`` lines) and, when the change cannot be read
as text, ``opaque`` with a reason (binary, mode change, rename, an empty file
operation, too large, unparsed). Our side comes from ``git diff -U3``, the
source bot's from GitLab's per-file diff entries.

**Located edits.** Each hunk is turned into an ordered list of edits. The
hunk's old image (context and removed lines) and new image (context and added
lines) are tokenized and aligned with ``difflib``; every non-equal run becomes
one edit ``(old line, token index, removed tokens, added tokens)``, located by
where it starts in the *old* file:

- **Prose files** (``proseExtensions``, asciidoc by default) are tokenized into
  words, each with its old line and its index in that line. Re-wrapping and
  whitespace change no words, so they produce no edit, and a word changed in a
  re-wrapped paragraph is located at the same old line and index as the same
  change made in place.
- **Other files** are tokenized into lines with all whitespace removed. A
  whitespace-only change produces no edit.

Word order and location are kept: the same word substitution in two different
sentences is two different edits. Two sides are *proven equivalent* only when,
against the same base commit, every file has the same operation and exactly
the same edit list, and nothing is opaque or incomplete (see ``compare.py``).
Vulkan identifiers are read from the edits' original text. ``similarity`` is a
triage number for the report and the judge, never a reason to match.
"""

from __future__ import annotations

import difflib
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
_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
REGULAR_MODE = "100644"


@dataclass
class FileChange:
    op: str = "modified"  # added | deleted | modified
    hunks: list[dict] = field(default_factory=list)  # {"oldStart": int, "lines": [str]}
    opaque: str | None = None  # why the change cannot be compared as text

    def to_json(self) -> dict:
        return {"op": self.op, "hunks": self.hunks, "opaque": self.opaque}

    @staticmethod
    def from_json(data: dict) -> FileChange:
        return FileChange(
            str(data.get("op") or "modified"),
            [
                {"oldStart": int(h["oldStart"]), "lines": list(h["lines"])}
                for h in data.get("hunks") or []
            ],
            data.get("opaque"),
        )

    def counts(self) -> tuple[int, int]:
        lines = [line for h in self.hunks for line in h["lines"]]
        return (
            sum(1 for line in lines if line.startswith("+")),
            sum(1 for line in lines if line.startswith("-")),
        )


def parse_hunks(text: str) -> tuple[list[dict], bool]:
    """Hunks of one file's diff text, and whether every line was understood."""
    hunks: list[dict] = []
    ok = True
    current: dict | None = None
    for line in text.splitlines():
        m = _HUNK.match(line)
        if m:
            current = {"oldStart": int(m.group(1)), "lines": []}
            hunks.append(current)
        elif line.startswith("\\"):
            continue
        elif current is not None and line[:1] in (" ", "-", "+"):
            current["lines"].append(line)
        else:
            ok = False
    return hunks, ok


def _header_path(line: str, prefix: str) -> str | None:
    rest = line[len(prefix) :].rstrip("\t")
    if rest == "/dev/null" or rest.startswith('"'):
        return None
    return rest[2:] if rest[:2] in ("a/", "b/") else rest


def parse_git_diff(text: str) -> dict[str, FileChange]:
    """``git diff`` output (several files) into ``{path: FileChange}``."""
    files: dict[str, FileChange] = {}
    blocks: list[list[str]] = []
    for line in text.splitlines():
        if line.startswith("diff --git "):
            blocks.append([line])
        elif blocks:
            blocks[-1].append(line)
    for block in blocks:
        parts = block[0][len("diff --git ") :].split(" b/", 1)
        fallback = parts[1] if len(parts) == 2 else None
        change = FileChange()
        old = new = None
        body_start = len(block)
        for i, line in enumerate(block[1:], start=1):
            if line.startswith("@@"):
                body_start = i
                break
            if line.startswith("--- "):
                old = _header_path(line, "--- ")
            elif line.startswith("+++ "):
                new = _header_path(line, "+++ ")
            elif line.startswith("new file mode "):
                change.op = "added"
                if line.split()[-1] != REGULAR_MODE:
                    change.opaque = "mode"
            elif line.startswith("deleted file mode "):
                change.op = "deleted"
            elif line.startswith(("old mode ", "new mode ")):
                change.opaque = "mode"
            elif line.startswith(("Binary files ", "GIT binary patch")):
                change.opaque = "binary"
            elif line.startswith(
                ("rename from ", "rename to ", "copy from ", "copy to ")
            ):
                change.opaque = "rename"
        hunks, ok = parse_hunks("\n".join(block[body_start:]))
        change.hunks = hunks
        if not ok and not change.opaque:
            change.opaque = "unparsed"
        if not hunks and not change.opaque:
            change.opaque = "empty-file" if change.op != "modified" else "no-text"
        path = new or old or fallback
        if not path:
            continue
        if path in files:
            files[path].opaque = files[path].opaque or "repeated"
        else:
            files[path] = change
    return files


def from_gitlab_entry(entry: dict) -> tuple[str, FileChange]:
    """One GitLab diff entry (``/diffs``, ``/changes``, ``/compare``)."""
    path = str(entry.get("new_path") or entry.get("old_path") or "")
    change = FileChange()
    if entry.get("new_file"):
        change.op = "added"
    elif entry.get("deleted_file"):
        change.op = "deleted"
    text = str(entry.get("diff") or "")
    hunks, ok = parse_hunks(text)
    change.hunks = hunks
    a_mode, b_mode = str(entry.get("a_mode") or ""), str(entry.get("b_mode") or "")
    renamed = entry.get("renamed_file") or (
        entry.get("old_path") and entry.get("old_path") != entry.get("new_path")
    )
    mode_changed = (change.op == "added" and b_mode not in ("", REGULAR_MODE)) or (
        change.op == "modified" and bool(a_mode and b_mode) and a_mode != b_mode
    )
    if renamed:
        change.opaque = "rename"
    elif entry.get("too_large") or entry.get("collapsed"):
        change.opaque = "too-large"
    elif mode_changed:
        change.opaque = "mode"
    elif not hunks:
        change.opaque = (
            "binary-or-empty" if text.strip() or change.op != "modified" else "no-text"
        )
    elif not ok:
        change.opaque = "unparsed"
    return path, change


def is_prose(path: str, prose_extensions: Iterable[str]) -> bool:
    lower = path.lower()
    return any(lower.endswith(ext.lower()) for ext in prose_extensions)


def _tokens(
    lines: list[tuple[int, str]], prose: bool
) -> list[tuple[str, int, int, str]]:
    """``(token, old line, index in line, raw text)``."""
    out = []
    for line_no, text in lines:
        if prose:
            for i, word in enumerate(text.split()):
                out.append((word, line_no, i, word))
        else:
            norm = _WS.sub("", text)
            if norm:
                out.append((norm, line_no, 0, text))
    return out


Edit = tuple[int, int, tuple[str, ...], tuple[str, ...]]


def hunk_edits(hunk: dict, prose: bool) -> tuple[list[Edit], list[str]]:
    """The located edits of one hunk, and the raw text of every edited token."""
    old_lines: list[tuple[int, str]] = []
    new_lines: list[tuple[int, str]] = []
    line_no = max(int(hunk["oldStart"]), 0)
    for line in hunk["lines"]:
        tag, text = line[:1], line[1:]
        if tag in (" ", "-"):
            old_lines.append((line_no, text))
            if tag == " ":
                new_lines.append((0, text))
            line_no += 1
        elif tag == "+":
            new_lines.append((0, text))
    old_t, new_t = _tokens(old_lines, prose), _tokens(new_lines, prose)
    matcher = difflib.SequenceMatcher(
        None, [t[0] for t in old_t], [t[0] for t in new_t], autojunk=False
    )
    edits: list[Edit] = []
    raw: list[str] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        where = (old_t[i1][1], old_t[i1][2]) if i1 < len(old_t) else (line_no, 0)
        removed = tuple(t[0] for t in old_t[i1:i2])
        added = tuple(t[0] for t in new_t[j1:j2])
        edits.append((where[0], where[1], removed, added))
        raw += [t[3] for t in old_t[i1:i2]] + [t[3] for t in new_t[j1:j2]]
    return edits, raw


@dataclass
class FileSummary:
    op: str
    opaque: str | None
    edits: list[Edit]
    identifiers: set[str]

    @property
    def substantive(self) -> bool:
        return bool(self.opaque) or self.op != "modified" or bool(self.edits)


def summarize_file(
    path: str, change: FileChange, prose_extensions: Iterable[str]
) -> FileSummary:
    prose = is_prose(path, prose_extensions)
    edits: list[Edit] = []
    idents: set[str] = set()
    for hunk in change.hunks:
        e, raw = hunk_edits(hunk, prose)
        edits += e
        for text in raw:
            idents.update(IDENTIFIER.findall(text))
    edits.sort()
    opaque = change.opaque if change.opaque != "no-text" else None
    return FileSummary(change.op, opaque, edits, idents)


@dataclass
class SideSummary:
    files: dict[tuple[str, str], FileSummary]  # (repo, path) -> substantive files only
    identifiers: set[str]
    opaque: list[str]  # "repo:path (reason)"


def summarize(
    repos: dict[str, dict[str, FileChange]], prose_extensions: Iterable[str]
) -> SideSummary:
    files: dict[tuple[str, str], FileSummary] = {}
    idents: set[str] = set()
    opaque: list[str] = []
    for repo in sorted(repos):
        for path in sorted(repos[repo]):
            s = summarize_file(path, repos[repo][path], prose_extensions)
            if not s.substantive:
                continue
            files[(repo, path)] = s
            idents |= s.identifiers
            if s.opaque:
                opaque.append(f"{repo}:{path} ({s.opaque})")
    return SideSummary(files, idents, opaque)


def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def similarity(a: SideSummary, b: SideSummary) -> float:
    """Triage only: overlap of the edited tokens, sum(min) / sum(max), 0..1."""

    def bag(s: SideSummary) -> Counter:
        c: Counter = Counter()
        for key, f in s.files.items():
            for _, _, removed, added in f.edits:
                c.update((key, "-", t) for t in removed)
                c.update((key, "+", t) for t in added)
        return c

    ca, cb = bag(a), bag(b)
    total = sum((ca | cb).values())
    return 1.0 if total == 0 else sum((ca & cb).values()) / total


def render(repos: dict[str, dict[str, FileChange]], limit: int) -> tuple[str, bool]:
    """A hunk listing for the judge, capped at ``limit`` bytes; True when truncated."""
    out: list[str] = []
    size = 0
    for repo in sorted(repos):
        for path in sorted(repos[repo]):
            change = repos[repo][path]
            block = [
                f"### {repo}: {path} [{change.op}]"
                + (
                    f" (not comparable as text: {change.opaque})"
                    if change.opaque
                    else ""
                )
            ]
            for h in change.hunks:
                block.append(f"@@ old line {h['oldStart']} @@")
                block += h["lines"]
            text = "\n".join(block) + "\n"
            n = len(text.encode("utf-8"))
            if size + n > limit:
                return "".join(out), True
            out.append(text)
            size += n
    return "".join(out), False
