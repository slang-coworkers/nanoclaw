"""Diff parsing and the substance-only normalization behind the shadow comparison.

Both sides end up as one shape, ``{path: FileChange}`` per repository: the
file's operation (``added``, ``deleted``, ``modified``), its hunks (old start
and count plus the ``' '``/``'-'``/``'+'`` lines) and, when the change cannot
be compared as text, ``opaque`` with a reason (binary, mode change, rename, an
empty file operation, an empty diff, undecodable, a control character, too
large, unparsed). Our side comes from ``git diff -U3``, the source bot's from
GitLab's per-file diff entries.

**Strict input.** Diff text is split on LF only, never on VT, FF, CR or
Unicode separators. Git output is bytes: headers must decode as strict UTF-8,
and a file whose lines do not, or that holds a control character other than
tab (CR only as a CRLF line end), a C1 control, U+2028/2029, a BOM or U+FFFD
(GitLab's mark for undecodable bytes), is opaque. Every hunk must fit its
header: exactly the declared old and new line counts, in order, without
overlap, with nothing but a "no newline" line after it. A git diff block that
is not fully understood makes ``parse_git_diff`` report a problem, and the
repository is then incomplete, never silently shorter.

**Located edits.** Each hunk is turned into an ordered list of edits. The
hunk's old image (context and removed lines) and new image (context and added
lines) are tokenized and aligned with ``difflib``; every non-equal run becomes
one edit ``(old line, token index, removed tokens, added tokens)``, located by
where it starts in the *old* file. Lines are tokenized one of two ways:

- **Exact** (every file but AsciiDoc, and all AsciiDoc that is not provably
  plain paragraph text): the line itself, with only a CRLF line end equalized
  and git's "no newline at end of file" marker ignored. ``"a b"`` and
  ``"a  b"`` differ, and so does indentation.
- **Words**, only in a ``.adoc`` file and only for plain paragraph text
  (``prose_map``: a paragraph none of whose lines is markup, outside every
  delimited block, no trailing whitespace or hard break, no ``hardbreaks`` in
  the file). Words are split on spaces and a blank line is a paragraph-break
  token, so re-wrapping a paragraph produces no edit but joining two does.
  Added lines are judged by the paragraph they form in the new image, up to
  the base lines just outside the hunk. The map comes from our side's base
  file (``FileChange.plain``); without it, everything is exact.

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
_DELIM_LINE = re.compile(
    r"^(?:(?P<fence>`{3,})[^`]*|-{4,}|\.{4,}|={4,}|\+{4,}|\*{4,}|_{4,}|/{4,}|--|[|,:!]={3,})[ \t]*$"
)
# Anything a hunk adds or removes that could open, close or underline something.
_DELIM_ANY = re.compile(r"^[ \t]*(?:([-.=+*_/~^'<`])\1|[|,:!]=)")
_NOT_PLAIN_START = re.compile(
    r"^(?:[ \t]|[=#\[.:*\-|>~^_'\"<{+/]|[0-9]+[.)][ \t]|[A-Za-z][.)][ \t]"
    r"|[ivxlcdmIVXLCDM]+\)[ \t]|[A-Za-z0-9_-]+::"
    r"|(?:NOTE|TIP|IMPORTANT|WARNING|CAUTION):)"
)
_NOT_PLAIN_ANYWHERE = (
    "`",
    "+",
    "|",
    "::",
    ";;",
    "\t",
    "pass:",
    "$$",
    "hardbreaks",
    "\\",
)
# A changed line of this shape can turn other, unchanged lines of the file
# into block, list or literal content, or switch hard breaks on: when any hunk
# adds or removes one, nothing in the file is re-wrapped (``structural_change``).
_STRUCTURAL = re.compile(
    r"^(?:[ \t]+\S|\[|\.[^ .\t]|[*.\-]+[ \t]|[0-9]+[.)][ \t]|[A-Za-z][.)][ \t]"
    r"|[ivxlcdmIVXLCDM]+\)[ \t]|=+[ \t]|#+[ \t]|\+$|:[A-Za-z0-9_!-]+:"
    r"|(?:include|ifdef|ifndef|ifeval|endif)::|[|,:!]=)"
)
_HUNK = re.compile(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(?: .*)?")
REGULAR_MODE = "100644"


@dataclass
class FileChange:
    op: str = "modified"  # added | deleted | modified
    hunks: list[dict] = field(default_factory=list)  # {"oldStart": int, "lines": [str]}
    opaque: str | None = None  # why the change cannot be compared as text
    plain: dict | None = None  # prose_map of the base file (our side)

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
                {
                    "oldStart": int(h["oldStart"]),
                    "oldCount": int(h.get("oldCount", 1)),
                    "lines": list(h["lines"]),
                }
                for h in data.get("hunks") or []
            ],
            data.get("opaque"),
            None
            if data.get("plain") is None
            else {
                "plain": [
                    [int(a), int(b)] for a, b in data["plain"].get("plain") or []
                ],
                "inBlock": [
                    [int(a), int(b)] for a, b in data["plain"].get("inBlock") or []
                ],
                "lines": int(data["plain"].get("lines") or 0),
            },
        )

    def counts(self) -> tuple[int, int]:
        lines = [line for h in self.hunks for line in h["lines"]]
        return (
            sum(1 for line in lines if line.startswith("+")),
            sum(1 for line in lines if line.startswith("-")),
        )


# Characters that are never compared through: C0 controls other than tab (a
# carriage return only as the CRLF line end), DEL, C1 controls, the Unicode
# line and paragraph separators, a byte order mark, and the replacement
# character (GitLab's mark for bytes it could not decode).
_BAD_CHARS = re.compile("[\x00-\x08\x0a-\x1f\x7f-\x9f  ﻿�]")


def split_lf(text: str) -> list[str]:
    """Lines split on LF only (never on VT, FF, CR, U+2028, ...)."""
    parts = text.split("\n")
    if parts and parts[-1] == "":
        parts.pop()
    return parts


def strip_cr(line: str) -> str:
    """One trailing CR (a CRLF line end) removed; nothing else."""
    return line.removesuffix("\r")


def bad_line(line: str) -> bool:
    return bool(_BAD_CHARS.search(strip_cr(line)))


def first_old_line(hunk: dict) -> int:
    """The old line the hunk's first line stands at (a 0-count hunk inserts after oldStart)."""
    start = int(hunk["oldStart"])
    return start if int(hunk.get("oldCount", 1)) else start + 1


def parse_hunks(text: str | list[str]) -> tuple[list[dict], bool]:
    """Hunks of one file's diff text, and whether every line was understood.

    Each ``@@ -a,b +c,d @@`` header is checked against its body: exactly ``b``
    context/removed and ``d`` context/added lines must follow, then only an
    optional ``\\ No newline at end of file`` line, then the next header or the
    end. Hunks must be in order and must not overlap. A truncated, padded or
    reordered hunk is not understood.
    """
    lines = split_lf(text) if isinstance(text, str) else text
    hunks: list[dict] = []
    i = 0
    prev_old = prev_new = (0, 0)  # (position, end) of the previous hunk
    while i < len(lines):
        m = _HUNK.fullmatch(lines[i])
        if not m:
            return hunks, False
        o_start, n_start = int(m.group(1)), int(m.group(3))
        o_count = 1 if m.group(2) is None else int(m.group(2))
        n_count = 1 if m.group(4) is None else int(m.group(4))
        if (o_count and o_start < 1) or (n_count and n_start < 1):
            return hunks, False
        o_pos = o_start if o_count else o_start + 1
        n_pos = n_start if n_count else n_start + 1
        if hunks and (
            o_pos < prev_old[1]
            or o_pos <= prev_old[0]
            or n_pos < prev_new[1]
            or n_pos <= prev_new[0]
        ):
            return hunks, False
        prev_old, prev_new = (o_pos, o_pos + o_count), (n_pos, n_pos + n_count)
        body: list[str] = []
        i += 1
        need_old, need_new = o_count, n_count
        while need_old or need_new:
            if i >= len(lines):
                return hunks, False  # truncated
            line = lines[i]
            tag = line[:1]
            if tag == " " and need_old and need_new:
                need_old, need_new = need_old - 1, need_new - 1
            elif tag == "-" and need_old:
                need_old -= 1
            elif tag == "+" and need_new:
                need_new -= 1
            elif tag == "\\" and body:
                body.append(line)  # "no newline at end of file": kept as an edit token
                i += 1
                continue
            else:
                return hunks, False
            body.append(line)
            i += 1
        if i < len(lines) and lines[i][:1] == "\\" and body:
            body.append(lines[i])
            i += 1
        hunks.append({"oldStart": o_start, "oldCount": o_count, "lines": body})
    return hunks, True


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


def parse_git_diff(data: bytes | str) -> tuple[dict[str, FileChange], list[str]]:
    """``git diff`` output (several files): ``{path: FileChange}`` and what was not understood.

    The output is split on LF bytes only. Header lines must decode as strict
    UTF-8; a file whose hunk text does not, or that holds a control character
    (see ``bad_line``), is kept but opaque (``undecodable``, ``control-char``),
    its hunks still checked for structure. Any problem (an unknown header
    line, an undecodable path, a hunk whose counts do not fit its body, a
    repeated path, text outside a file block) is listed; the caller must then
    treat the whole diff as incomplete.
    """
    raw = data.encode("utf-8") if isinstance(data, str) else data
    files: dict[str, FileChange] = {}
    problems: list[str] = []
    blocks: list[list[bytes]] = []
    records = raw.split(b"\n")
    if records and records[-1] == b"":
        records.pop()
    for n, line in enumerate(records):
        if line.startswith(b"diff --git "):
            blocks.append([line])
        elif blocks:
            blocks[-1].append(line)
        elif line.strip():
            problems.append(f"text before the first file block (line {n + 1})")
    for number, block in enumerate(blocks, start=1):
        body_start = next(
            (i for i, line in enumerate(block) if i and line.startswith(b"@@")),
            len(block),
        )
        try:
            head = [line.decode("utf-8") for line in block[:body_start]]
        except UnicodeDecodeError:
            problems.append(f"file block {number} has an undecodable header")
            continue
        change = FileChange()
        old = new = None
        heads = _git_line_paths(head[0][len("diff --git ") :])
        understood = heads is not None and not any(bad_line(h) for h in head)
        for line in head[1:]:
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
        body = block[body_start:]
        try:
            text = [line.decode("utf-8") for line in body]
            reason = "control-char" if any(bad_line(t) for t in text) else None
        except UnicodeDecodeError:
            text = [line.decode("latin-1") for line in body]  # structure check only
            reason = "undecodable"
        hunks, ok = parse_hunks(text)
        understood &= ok
        change.hunks = [] if reason else hunks
        if reason and not change.opaque:
            change.opaque = reason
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
    bad = any(bad_line(line) for line in split_lf(text))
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
    elif bad:
        change.opaque = "control-char"  # or U+FFFD: bytes GitLab could not decode
        change.hunks = []
    elif not ok:
        # A hunk that does not fit its header, or text that is no hunk at all.
        change.opaque = "unparsed" if text.startswith("@@") else "binary-or-empty"
    elif not hunks:
        change.opaque = (
            "binary-or-empty"
            if text.strip() or change.op != "modified"
            else "empty-diff"
        )
    return path, change


def is_prose(path: str, prose_extensions: Iterable[str]) -> bool:
    """Only AsciiDoc may be re-wrapped; ``proseExtensions`` can narrow that, never widen it."""
    lower = path.lower()
    return lower.endswith(".adoc") and ".adoc" in {e.lower() for e in prose_extensions}


def plain_content(line: str) -> bool:
    """Whether an AsciiDoc line, by its own text, may be re-wrapped: plain paragraph words.

    Not plain: trailing whitespace, a block delimiter, anything that starts
    like markup (indent, title, list, attribute, heading, comment, directive,
    break), and anything holding a code span, passthrough, hard break (``+``),
    table cell, definition list, tab or document-wide ``hardbreaks``.
    """
    if not line:
        return True
    if line != line.rstrip(" \t") or not line.strip():
        return False
    if _DELIM_LINE.match(line) or _NOT_PLAIN_START.match(line):
        return False
    return not any(x in line for x in _NOT_PLAIN_ANYWHERE)


def _add(ranges: list[list[int]], n: int) -> None:
    if ranges and ranges[-1][1] == n - 1:
        ranges[-1][1] = n
    else:
        ranges.append([n, n])


def _delimiter(line: str) -> str | None:
    """The closing text for a line that opens a delimited block, or None.

    AsciiDoc closes a block only with a line exactly equal to its opening
    delimiter (same character, same length); a fenced block (backticks) only
    with the same backtick run.
    """
    m = _DELIM_LINE.match(line)
    if not m:
        return None
    return m.group("fence") or m.group(0).rstrip(" \t")


def prose_map(text: str) -> dict:
    """Where an AsciiDoc file may be re-wrapped: ``{"plain", "inBlock", "lines"}``.

    Lines are split on LF only. ``plain`` holds the blank lines outside every
    delimited block and the lines of every paragraph (a run of non-blank
    lines) whose every line passes ``plain_content``: one markup line (a
    ``[source]`` attribute, an indented first line, a title) makes its whole
    paragraph exact. ``inBlock`` holds every position ``n`` (0 = before the
    first line) after which a block is open, so a line inserted there would be
    block content. A block is closed only by its exact delimiter; an
    unterminated block makes the rest of the file not plain. Nothing is plain
    in a file with a control character, ``hardbreaks``, or a delimiter-like
    line right under a text line (a two-line section title is ambiguous).
    """
    lines = [strip_cr(line) for line in split_lf(text)]
    total = len(lines)
    nothing = {"plain": [], "inBlock": [[0, total]], "lines": total}
    if "hardbreaks" in text or any(bad_line(line) for line in lines):
        return nothing
    status: list[str] = []  # blank | ok | bad
    in_block: list[list[int]] = []
    open_delim: str | None = None
    for n, line in enumerate(lines, start=1):
        if open_delim is not None:
            if line == open_delim:
                open_delim = None
            status.append("bad")
        elif (close := _delimiter(line)) is not None:
            if n > 1 and status[-1] == "ok" and line[:1] in "=-~^+":
                return nothing
            open_delim = close
            status.append("bad")
        elif not line:
            status.append("blank")
        else:
            status.append("ok" if plain_content(line) else "bad")
        if open_delim is not None:
            _add(in_block, n)
    plain: list[list[int]] = []
    n = 0
    while n < total:
        if status[n] == "blank":
            _add(plain, n + 1)
            n += 1
            continue
        end = n
        while end < total and status[end] != "blank":
            end += 1
        if all(s == "ok" for s in status[n:end]):
            for k in range(n, end):
                _add(plain, k + 1)
        n = end
    return {"plain": plain, "inBlock": in_block, "lines": total}


def plain_lines(text: str) -> list[list[int]]:
    return prose_map(text)["plain"]


def _in_ranges(n: int, ranges: list[list[int]]) -> bool:
    return any(a <= n <= b for a, b in ranges)


Token = tuple[
    str, str
]  # ("W", word), ("L", exact line) or ("P", "") paragraph break: never equal across kinds


ProseMap = dict


def no_newline_lines(hunk: dict) -> set[int]:
    """Indexes of hunk lines followed by git's "no newline at end of file" marker."""
    lines = hunk["lines"]
    return {i - 1 for i, line in enumerate(lines) if line[:1] == "\\" and i}


def _line_classes(hunk: dict, prose: bool, pmap: ProseMap | None) -> list[bool]:
    """For every hunk line, whether it may be split into words (plain paragraph text).

    A removed line is plain when the base map says so. For the new image
    (context and added lines) paragraphs are rebuilt inside the hunk: an
    added line must pass ``plain_content`` and not sit inside a base block,
    and its whole new paragraph must be plain, up to the base lines just
    outside the hunk. A context line must be plain in both images. A hunk
    that adds or removes a delimiter-like line, or has no map, is all lines.
    """
    lines = hunk["lines"]
    no_eol = no_newline_lines(hunk)
    if not prose or pmap is None:
        return [False] * len(lines)
    if any(line[:1] in "+-" and _DELIM_ANY.match(strip_cr(line[1:])) for line in lines):
        return [False] * len(lines)
    plain, in_block = pmap.get("plain") or [], pmap.get("inBlock") or []
    total = int(pmap.get("lines") or 0)

    def base_plain(n: int) -> bool:
        return n < 1 or n > total or _in_ranges(n, plain)

    first = first_old_line(hunk)
    line_no = first
    old_ok: dict[int, bool] = {}
    new_img: list[tuple[int, bool, bool]] = []  # (index, plain on its own, blank)
    for i, line in enumerate(lines):
        tag, text = line[:1], strip_cr(line[1:])
        if tag == "\\":
            continue
        if tag in (" ", "-"):
            old_ok[i] = _in_ranges(line_no, plain)
            if tag == " ":
                new_img.append((i, old_ok[i], not text))
            line_no += 1
        else:
            inside = _in_ranges(line_no - 1, in_block)
            new_img.append((i, not inside and plain_content(text), not text))
    new_ok: dict[int, bool] = {}
    k = 0
    while k < len(new_img):
        if new_img[k][2]:
            new_ok[new_img[k][0]] = new_img[k][1]
            k += 1
            continue
        end = k
        while end < len(new_img) and not new_img[end][2]:
            end += 1
        ok = all(item[1] for item in new_img[k:end])
        if k == 0:
            ok = ok and base_plain(first - 1)
        if end == len(new_img):
            ok = ok and base_plain(line_no)
        for item in new_img[k:end]:
            new_ok[item[0]] = ok
        k = end
    out = []
    for i, line in enumerate(lines):
        tag = line[:1]
        if tag == "\\" or i in no_eol:
            out.append(False)  # the marker, and a last line without newline: exact
        elif tag == "-":
            out.append(old_ok[i])
        elif tag == "+":
            out.append(new_ok[i])
        else:
            out.append(old_ok[i] and new_ok[i])
    return out


def hunk_mode(hunk: dict, prose: bool, plain: ProseMap | None) -> str:
    """``words`` (every line plain), ``mixed``, or ``lines`` (every line exact)."""
    classes = _line_classes(hunk, prose, plain)
    if classes and all(classes):
        return "words"
    return "mixed" if any(classes) else "lines"


def _tokens(line: str, words: bool, crlf: bool = True) -> list[tuple[Token, int, str]]:
    """``(token, index in line, raw text)`` of one line.

    A trailing CR is dropped only when it is part of a CRLF ending (``crlf``);
    on a last line without newline it is a real byte and stays.
    """
    text = strip_cr(line) if crlf else line
    if not words:
        return [(("L", text), 0, text)]
    if not text:
        return [(("P", ""), 0, "")]  # a paragraph break: no word can equal it
    return [(("W", w), i, w) for i, w in enumerate(w for w in text.split(" ") if w)]


Edit = tuple[int, int, tuple[Token, ...], tuple[Token, ...]]


class AlignTooLarge(ValueError):
    """A hunk has more tokens than the alignment bound allows."""


DEFAULT_MAX_ALIGN_TOKENS = 5000
NO_NEWLINE: Token = ("N", "")  # git's "\ No newline at end of file" after a line


def hunk_edits(
    hunk: dict,
    prose: bool,
    plain: ProseMap | None = None,
    max_tokens: int = DEFAULT_MAX_ALIGN_TOKENS,
) -> tuple[list[Edit], list[str]]:
    """The located edits of one hunk, and the raw text of every edited token.

    A "no newline at end of file" marker is a token of the image(s) its line
    belongs to, so adding or dropping the final newline is an edit. More than
    ``max_tokens`` tokens raise ``AlignTooLarge`` before any alignment, which
    bounds the quadratic ``SequenceMatcher`` work.
    """
    classes = _line_classes(hunk, prose, plain)
    no_eol = no_newline_lines(hunk)
    old_t: list[tuple[Token, int, int, str]] = []  # (token, old line, index, raw)
    new_t: list[tuple[Token, int, int, str]] = []
    line_no = first_old_line(hunk)
    lines = hunk["lines"]
    for i, (line, words) in enumerate(zip(lines, classes)):
        tag, text = line[:1], line[1:]
        if tag == "\\":
            prev = lines[i - 1][:1] if i else ""
            if prev in (" ", "-"):
                old_t.append((NO_NEWLINE, line_no - 1, 1 << 20, ""))
            if prev in (" ", "+"):
                new_t.append((NO_NEWLINE, 0, 1 << 20, ""))
            continue
        toks = _tokens(text, words, crlf=i not in no_eol)
        if tag in (" ", "-"):
            old_t += [(t, line_no, k, raw) for t, k, raw in toks]
            if tag == " ":
                new_t += [(t, 0, k, raw) for t, k, raw in toks]
            line_no += 1
        elif tag == "+":
            new_t += [(t, 0, k, raw) for t, k, raw in toks]
        if len(old_t) + len(new_t) > max_tokens:
            raise AlignTooLarge(f"more than {max_tokens} tokens in one hunk")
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


def structural_change(change: FileChange) -> bool:
    """Whether any hunk adds or removes a line that can restructure the file.

    A block delimiter, an attribute, anchor or block title line, a list marker,
    an indented (literal) line, a heading, a list continuation, an attribute
    entry, an include or conditional directive, a table fence, or
    ``hardbreaks`` anywhere. Such a change can turn unchanged lines in *other*
    hunks into listing or literal content, so the caller compares the whole
    file exactly, on both sides.
    """
    for h in change.hunks:
        for line in h["lines"]:
            if line[:1] not in "+-":
                continue
            text = strip_cr(line[1:])
            if (
                "hardbreaks" in text
                or _DELIM_ANY.match(text)
                or _DELIM_LINE.match(text)
                or _STRUCTURAL.match(text)
            ):
                return True
    return False


def summarize_file(
    path: str,
    change: FileChange,
    prose_extensions: Iterable[str],
    plain: ProseMap | None = None,
    max_tokens: int = DEFAULT_MAX_ALIGN_TOKENS,
) -> FileSummary:
    prose = is_prose(path, prose_extensions)
    if structural_change(change):
        plain = (
            None  # structure changed somewhere in the file: compare all of it exactly
        )
    edits: list[Edit] = []
    idents: set[str] = set()
    for hunk in change.hunks:
        try:
            e, raw = hunk_edits(hunk, prose, plain, max_tokens)
        except AlignTooLarge:
            return FileSummary(
                change.op, change.opaque or "too-large-to-align", [], set()
            )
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
    max_tokens: int = DEFAULT_MAX_ALIGN_TOKENS,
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
                max_tokens,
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
