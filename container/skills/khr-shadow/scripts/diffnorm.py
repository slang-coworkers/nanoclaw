"""Diff parsing and the substance-only normalization behind the shadow comparison.

Both sides end up as one shape, ``{path: FileChange}`` per repository: the
file's operation (``added``, ``deleted``, ``modified``), its hunks (old start
line plus the ``' '``/``'-'``/``'+'`` lines) and, when the change cannot be read
as text, ``opaque`` with a reason (binary, mode change, rename, an empty file
operation, an empty diff, too large, unparsed). Our side comes from
``git diff -U3``, the source bot's from GitLab's per-file diff entries. A git
diff block that is not fully understood (an unknown header line, a path that
cannot be decoded) makes ``parse_git_diff`` report a problem: the repository
is then incomplete, never silently shorter.

**Located edits.** Each hunk is turned into an ordered list of edits. The
hunk's old image (context and removed lines) and new image (context and added
lines) are tokenized and aligned with ``difflib``; every non-equal run becomes
one edit ``(old line, token index, removed tokens, added tokens)``, located by
where it starts in the *old* file. A hunk is tokenized in one of two modes:

- **Lines** (the default, and always for non-prose files): each line exactly,
  with only a trailing ``\r`` removed (CRLF against LF) and git's "no newline
  at end of file" marker ignored. No other whitespace is normalized:
  ``"a b"`` and ``"a  b"`` differ, and so does indentation.
- **Words**, only for a prose file (``proseExtensions``) and only when the
  whole hunk is plain paragraph text: every old-image line is a *plain* line
  of the base file (``plain_lines``: outside any delimited block, table or
  listing, not indented, no code span, passthrough, list marker, title,
  attribute or directive), and every added line passes the same content test.
  Words are split on whitespace and a blank line is a paragraph-break token,
  so re-wrapping a paragraph produces no edit but joining two paragraphs
  does. The plain-line map comes from our side's base file
  (``FileChange.plain``); without it, the hunk is compared as lines.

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
_DELIM = re.compile(
    r"^(?:-{4,}|\.{4,}|={4,}|\+{4,}|\*{4,}|_{4,}|/{4,}|~{3,}.*|`{3,}.*|--|[|,:!]===.*)\s*$"
)
_NOT_PLAIN_START = re.compile(
    r"^(?:\s|[=#\[.:*\-|>]|//|<|[0-9]+[.)]\s|[A-Za-z]+::|ifn?def::|endif::|include::)"
)
_NOT_PLAIN_ANYWHERE = ("`", "+", "|", "::", "\t")
PARAGRAPH = "\u00b6"
_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
REGULAR_MODE = "100644"


@dataclass
class FileChange:
    op: str = "modified"  # added | deleted | modified
    hunks: list[dict] = field(default_factory=list)  # {"oldStart": int, "lines": [str]}
    opaque: str | None = None  # why the change cannot be compared as text
    plain: dict[str, list[list[int]]] | None = (
        None  # prose_map of the base file (our side)
    )

    def to_json(self) -> dict:
        out: dict = {"op": self.op, "hunks": self.hunks, "opaque": self.opaque}
        if self.plain is not None:
            out["plain"] = self.plain
        return out

    @staticmethod
    def from_json(data: dict) -> FileChange:
        return FileChange(
            str(data.get("op") or "modified"),
            [
                {"oldStart": int(h["oldStart"]), "lines": list(h["lines"])}
                for h in data.get("hunks") or []
            ],
            data.get("opaque"),
            None
            if data.get("plain") is None
            else {
                k: [[int(a), int(b)] for a, b in data["plain"].get(k) or []]
                for k in ("plain", "inBlock")
            },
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


_C_ESCAPES = {
    "a": 7,
    "b": 8,
    "t": 9,
    "n": 10,
    "v": 11,
    "f": 12,
    "r": 13,
    '"': 34,
    "\\": 92,
}


def unquote_c(text: str) -> tuple[str | None, str]:
    """Git's C-style quoted path at the start of ``text``: (path, rest); path None if bad."""
    if not text.startswith('"'):
        return None, text
    out = bytearray()
    i = 1
    while i < len(text):
        ch = text[i]
        if ch == '"':
            try:
                return out.decode("utf-8"), text[i + 1 :]
            except UnicodeDecodeError:
                return None, text
        if ch == "\\":
            nxt = text[i + 1 : i + 2]
            if nxt in _C_ESCAPES:
                out.append(_C_ESCAPES[nxt])
                i += 2
                continue
            octal = text[i + 1 : i + 4]
            if len(octal) == 3 and all(c in "01234567" for c in octal):
                out.append(int(octal, 8) & 0xFF)
                i += 4
                continue
            return None, text
        out += ch.encode("utf-8")
        i += 1
    return None, text


def _header_path(rest: str) -> tuple[str | None, bool]:
    """A ``---``/``+++`` path: (path, or None for /dev/null; understood)."""
    rest = rest.rstrip("\t")
    if rest == "/dev/null":
        return None, True
    if rest.startswith('"'):
        path, tail = unquote_c(rest)
        if path is None or tail.strip():
            return None, False
    else:
        path = rest
    if path[:2] not in ("a/", "b/"):
        return None, False
    return path[2:], True


def _git_line_paths(rest: str) -> tuple[str, str] | None:
    """The two paths of ``diff --git <a> <b>``, quoted or not; None if ambiguous."""
    if rest.startswith('"'):
        a, tail = unquote_c(rest)
        if a is None or not tail.startswith(" "):
            return None
        tail = tail[1:]
        if tail.startswith('"'):
            b, end = unquote_c(tail)
            if b is None or end:
                return None
        else:
            b = tail
        return (a[2:], b[2:]) if a[:2] == "a/" and b[:2] == "b/" else None
    if rest.endswith('"'):
        k = rest.find(' "')
        if k == -1:
            return None
        b, end = unquote_c(rest[k + 1 :])
        a = rest[:k]
        if b is None or end or a[:2] != "a/" or b[:2] != "b/":
            return None
        return a[2:], b[2:]
    # Unquoted: with renames off both paths are equal, "a/<p> b/<p>".
    n = (len(rest) - 5) // 2
    p = rest[2 : 2 + n]
    if n > 0 and rest == f"a/{p} b/{p}":
        return p, p
    return None


_HEADER_OK = ("index ", "similarity index ", "dissimilarity index ")


def parse_git_diff(text: str) -> tuple[dict[str, FileChange], list[str]]:
    """``git diff`` output (several files): ``{path: FileChange}`` and what was not understood.

    Any problem (an unknown header line, an undecodable path, a repeated path,
    text outside a file block) is listed; the caller must then treat the whole
    diff as incomplete.
    """
    files: dict[str, FileChange] = {}
    problems: list[str] = []
    blocks: list[list[str]] = []
    for n, line in enumerate(text.splitlines()):
        if line.startswith("diff --git "):
            blocks.append([line])
        elif blocks:
            blocks[-1].append(line)
        elif line.strip():
            problems.append(f"text before the first file block (line {n + 1})")
    for number, block in enumerate(blocks, start=1):
        change = FileChange()
        old = new = None
        heads = _git_line_paths(block[0][len("diff --git ") :])
        understood = heads is not None
        body_start = len(block)
        for i, line in enumerate(block[1:], start=1):
            if line.startswith("@@"):
                body_start = i
                break
            if line.startswith("--- "):
                old, ok = _header_path(line[4:])
                understood &= ok
            elif line.startswith("+++ "):
                new, ok = _header_path(line[4:])
                understood &= ok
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
            elif not line.startswith(_HEADER_OK):
                understood = False
        hunks, ok = parse_hunks("\n".join(block[body_start:]))
        change.hunks = hunks
        understood &= ok
        if not hunks and not change.opaque:
            change.opaque = "empty-file" if change.op != "modified" else "no-text"
        path = new or old or (heads[1] if heads else None)
        if heads is not None and path not in heads:
            understood = False
        if not understood or not path:
            problems.append(f"file block {number} not understood")
            continue
        if path in files:
            problems.append(f"file block {number} repeats a path")
            continue
        files[path] = change
    return files, problems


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
            "binary-or-empty"
            if text.strip() or change.op != "modified"
            else "empty-diff"
        )
    elif not ok:
        change.opaque = "unparsed"
    return path, change


def is_prose(path: str, prose_extensions: Iterable[str]) -> bool:
    lower = path.lower()
    return any(lower.endswith(ext.lower()) for ext in prose_extensions)


def plain_content(line: str) -> bool:
    """Whether a prose line, by its own text, may be re-wrapped: plain paragraph words."""
    if not line.strip():
        return True
    if _DELIM.match(line) or _NOT_PLAIN_START.match(line):
        return False
    return not any(x in line for x in _NOT_PLAIN_ANYWHERE)


def _add(ranges: list[list[int]], n: int) -> None:
    if ranges and ranges[-1][1] == n - 1:
        ranges[-1][1] = n
    else:
        ranges.append([n, n])


def prose_map(text: str) -> dict[str, list[list[int]]]:
    """Where a prose file may be re-wrapped: ``{"plain": ranges, "inBlock": ranges}``.

    ``plain`` holds the lines (1-based) outside every delimited block (listing,
    literal, example, sidebar, passthrough, comment, table, fenced code) that
    are not a delimiter and pass ``plain_content``. ``inBlock`` holds every
    position ``n`` (0 = before the first line) after which a block is open, so
    a line inserted there would be block content. A block attribute line such
    as ``[source]`` is itself not plain. An unterminated block makes the rest of
    the file not plain.
    """
    plain: list[list[int]] = []
    in_block: list[list[int]] = []
    open_delim: str | None = None
    for n, raw in enumerate(text.splitlines(), start=1):
        line = raw.rstrip("\r")
        stripped = line.strip()
        fence = stripped[:3] if stripped[:3] in ("```", "~~~") else None
        if open_delim is not None:
            if _DELIM.match(line) and (stripped == open_delim or fence == open_delim):
                open_delim = None
        elif _DELIM.match(line):
            open_delim = fence or stripped
        elif plain_content(line):
            _add(plain, n)
        if open_delim is not None:
            _add(in_block, n)
    return {"plain": plain, "inBlock": in_block}


def plain_lines(text: str) -> list[list[int]]:
    return prose_map(text)["plain"]


def _in_ranges(n: int, ranges: list[list[int]]) -> bool:
    return any(a <= n <= b for a, b in ranges)


Token = tuple[str, str]  # ("W", word) or ("L", exact line): a line never equals a word


ProseMap = dict[str, list[list[int]]]


def _line_classes(hunk: dict, prose: bool, pmap: ProseMap | None) -> list[bool]:
    """For every hunk line, whether it may be split into words (plain paragraph text).

    An old line (context or removed) is plain when the base file's map says so.
    An added line is plain when its own text is (``plain_content``) and it is
    not inserted inside a delimited block (``inBlock`` after the preceding old
    line). A hunk that adds or removes a block delimiter, or has no map, is
    all lines.
    """
    lines = hunk["lines"]
    if not prose or pmap is None:
        return [False] * len(lines)
    if any(line[:1] in "+-" and _DELIM.match(line[1:].rstrip("\r")) for line in lines):
        return [False] * len(lines)
    plain, in_block = pmap.get("plain") or [], pmap.get("inBlock") or []
    out = []
    line_no = max(int(hunk["oldStart"]), 0)
    for line in lines:
        if line[:1] in (" ", "-"):
            out.append(_in_ranges(line_no, plain))
            line_no += 1
        else:
            inside = _in_ranges(line_no - 1, in_block)
            out.append(not inside and plain_content(line[1:].rstrip("\r")))
    return out


def hunk_mode(hunk: dict, prose: bool, plain: ProseMap | None) -> str:
    """``words`` (every line plain), ``mixed``, or ``lines`` (every line exact)."""
    classes = _line_classes(hunk, prose, plain)
    if classes and all(classes):
        return "words"
    return "mixed" if any(classes) else "lines"


def _tokens(line: str, words: bool) -> list[tuple[Token, int, str]]:
    """``(token, index in line, raw text)`` of one line."""
    text = line.rstrip("\r")
    if not words:
        return [(("L", text), 0, text)]
    if not text.strip():
        return [(("W", PARAGRAPH), 0, "")]
    return [(("W", w), i, w) for i, w in enumerate(text.split())]


Edit = tuple[int, int, tuple[Token, ...], tuple[Token, ...]]


def hunk_edits(
    hunk: dict, prose: bool, plain: ProseMap | None = None
) -> tuple[list[Edit], list[str]]:
    """The located edits of one hunk, and the raw text of every edited token."""
    classes = _line_classes(hunk, prose, plain)
    old_t: list[tuple[Token, int, int, str]] = []  # (token, old line, index, raw)
    new_t: list[tuple[Token, int, int, str]] = []
    line_no = max(int(hunk["oldStart"]), 0)
    for line, words in zip(hunk["lines"], classes):
        tag, text = line[:1], line[1:]
        toks = _tokens(text, words)
        if tag in (" ", "-"):
            old_t += [(t, line_no, i, raw) for t, i, raw in toks]
            if tag == " ":
                new_t += [(t, 0, i, raw) for t, i, raw in toks]
            line_no += 1
        elif tag == "+":
            new_t += [(t, 0, i, raw) for t, i, raw in toks]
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
    path: str,
    change: FileChange,
    prose_extensions: Iterable[str],
    plain: ProseMap | None = None,
) -> FileSummary:
    prose = is_prose(path, prose_extensions)
    edits: list[Edit] = []
    idents: set[str] = set()
    for hunk in change.hunks:
        e, raw = hunk_edits(hunk, prose, plain)
        edits += e
        for text in raw:
            idents.update(IDENTIFIER.findall(text))
    edits.sort()
    # An opaque change is never noise: a listed change without text stays opaque.
    return FileSummary(change.op, change.opaque, edits, idents)


@dataclass
class SideSummary:
    files: dict[tuple[str, str], FileSummary]  # (repo, path) -> substantive files only
    identifiers: set[str]
    opaque: list[str]  # "repo:path (reason)"


def summarize(
    repos: dict[str, dict[str, FileChange]],
    prose_extensions: Iterable[str],
    plain: dict[tuple[str, str], ProseMap | None] | None = None,
) -> SideSummary:
    """``plain`` maps (repo, path) to the base file's plain lines (from our side)."""
    files: dict[tuple[str, str], FileSummary] = {}
    idents: set[str] = set()
    opaque: list[str] = []
    for repo in sorted(repos):
        for path in sorted(repos[repo]):
            s = summarize_file(
                path,
                repos[repo][path],
                prose_extensions,
                (plain or {}).get((repo, path)),
            )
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
