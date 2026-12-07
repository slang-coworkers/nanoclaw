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
lines) are read in one linear pass: every run of removed/added lines between
context lines becomes one edit ``(old line, index, removed lines, added
lines)``, trimmed of lines common to both ends of the run and located by
where it starts in the *old* file. There is no alignment search, so the work
is linear in the hunk; two diffs that place the same change differently
differ, and go to the judge. Every file, AsciiDoc included, is compared as
**exact lines**: only a CR that is part of a real CRLF ending is dropped, and
whether a line ends with a newline (git's "no newline at end of file"
marker) is part of that line's token, so adding or dropping the final newline
is an edit, trimming can never move it to another line, and a lone final CR
is a real byte. ``"a b"`` and ``"a  b"`` differ, and so does a re-wrapped paragraph:
any file can be included into a source block, so re-wrapping can never be
proven harmless here. Such differences go to the judge. A hunk with more than
``max_tokens`` lines is not read: its file is opaque (``too-large-to-align``).

Two sides are *proven equivalent* only when, against the same base commit,
every file has the same operation and exactly the same edit list, and nothing
is opaque or incomplete (see ``compare.py``). Vulkan identifiers are read from
the edited lines; one is *touched* when the file's edits change how often it
occurs, so moving or re-wrapping text that names it touches nothing.
``similarity`` is a triage number for the report and the judge, never a
reason to match.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

# vkCmdFoo, VkBarInfo, PFN_vkFoo, VK_EXT_foo / VK_STRUCTURE_TYPE_..., VUID-...
IDENTIFIER = re.compile(
    r"(?<![A-Za-z0-9_])(?:VUID-[A-Za-z0-9_-]*[A-Za-z0-9_]"
    r"|PFN_vk[A-Za-z0-9_]+|vk[A-Z][A-Za-z0-9_]*|Vk[A-Z][A-Za-z0-9_]*"
    r"|VK_[A-Za-z0-9_]+)"
)
_HUNK = re.compile(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@(?: .*)?")
REGULAR_MODE = "100644"


@dataclass
class FileChange:
    op: str = "modified"  # added | deleted | modified
    hunks: list[dict] = field(default_factory=list)  # {"oldStart", "oldCount", "lines"}
    opaque: str | None = None  # why the change cannot be compared as text

    def to_json(self) -> dict:
        return {"op": self.op, "hunks": self.hunks, "opaque": self.opaque}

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
    end. Hunks must be in order and must not overlap, and each new start must
    equal its old start plus the line-count change of every earlier hunk (a
    0-count side names the line before it). A truncated, padded, reordered,
    shifted or missing hunk is not understood.
    """
    lines = split_lf(text) if isinstance(text, str) else text
    hunks: list[dict] = []
    i = 0
    prev_old = prev_new = (0, 0)  # (position, end) of the previous hunk
    delta = 0  # lines added minus removed by the hunks so far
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
        # Unified-diff positions: the new start is the old start moved by
        # every earlier hunk's line-count change. A missing or shifted hunk
        # breaks this and the diff is not understood.
        if n_pos - o_pos != delta:
            return hunks, False
        if hunks and (
            o_pos < prev_old[1]
            or o_pos <= prev_old[0]
            or n_pos < prev_new[1]
            or n_pos <= prev_new[0]
        ):
            return hunks, False
        prev_old, prev_new = (o_pos, o_pos + o_count), (n_pos, n_pos + n_count)
        delta += n_count - o_count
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
                body.append(line)  # "no newline at end of file": marks the line before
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


# ("L", exact line, ends with a newline): whether the line is terminated is
# part of the line itself, so trimming can never separate the two.
Token = tuple[str, str, bool]
Edit = tuple[int, int, tuple[Token, ...], tuple[Token, ...]]
DEFAULT_MAX_ALIGN_TOKENS = 5000


class AlignTooLarge(ValueError):
    """A hunk has more tokens than the alignment bound allows."""


def no_newline_lines(hunk: dict) -> set[int]:
    """Indexes of hunk lines followed by git's "no newline at end of file" marker."""
    lines = hunk["lines"]
    return {i - 1 for i, line in enumerate(lines) if line[:1] == "\\" and i}


def _trimmed(
    old: list[tuple[Token, int]], new: list[tuple[Token, int]], at: int
) -> Edit | None:
    """One change run as an edit, with the lines it does not change trimmed off."""
    head = 0
    while head < len(old) and head < len(new) and old[head][0] == new[head][0]:
        head += 1
    tail = 0
    while (
        tail < len(old) - head
        and tail < len(new) - head
        and old[-1 - tail][0] == new[-1 - tail][0]
    ):
        tail += 1
    removed, added = old[head : len(old) - tail], new[head : len(new) - tail]
    if not removed and not added:
        return None
    where = removed[0][1] if removed else (old[head][1] if head < len(old) else at)
    return (where, 0, tuple(t[0] for t in removed), tuple(t[0] for t in added))


def hunk_edits(hunk: dict, max_tokens: int = DEFAULT_MAX_ALIGN_TOKENS) -> list[Edit]:
    """The located edits of one hunk.

    One linear pass: each maximal run of ``-``/``+`` lines between context
    lines is one edit, with lines common to the start or end of both sides of
    the run trimmed off, located at the old line where it starts. No
    alignment search: the work is linear in the hunk. Each line is one exact
    token ``("L", text, terminated)``: a CR is dropped only as part of a CRLF
    ending (never on a line followed by the "no newline" marker), and whether
    the line ends with a newline is part of its token, never a token of its
    own that trimming could move. More than ``max_tokens`` lines raise
    ``AlignTooLarge``.
    """
    lines = hunk["lines"]
    if len(lines) > max_tokens:
        raise AlignTooLarge(f"more than {max_tokens} lines in one hunk")
    no_eol = no_newline_lines(hunk)
    edits: list[Edit] = []
    old_run: list[tuple[Token, int]] = []  # (token, old line)
    new_run: list[tuple[Token, int]] = []
    line_no = first_old_line(hunk)

    def close() -> None:
        if old_run or new_run:
            edit = _trimmed(old_run, new_run, line_no)
            if edit:
                edits.append(edit)
        old_run.clear()
        new_run.clear()

    for i, line in enumerate(lines):
        tag, text = line[:1], line[1:]
        if tag == "\\":
            continue  # its line's token already says it has no newline
        terminated = i not in no_eol
        if terminated:
            text = strip_cr(text)
        tok: Token = ("L", text, terminated)
        if tag == " ":
            close()
            line_no += 1
        elif tag == "-":
            old_run.append((tok, line_no))
            line_no += 1
        elif tag == "+":
            new_run.append((tok, 0))
    close()
    return edits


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
    path: str, change: FileChange, max_tokens: int = DEFAULT_MAX_ALIGN_TOKENS
) -> FileSummary:
    edits: list[Edit] = []
    removed: Counter = Counter()
    added: Counter = Counter()
    for hunk in change.hunks:
        try:
            e = hunk_edits(hunk, max_tokens)
        except AlignTooLarge:
            return FileSummary(
                change.op, change.opaque or "too-large-to-align", [], set()
            )
        edits += e
        for _, _, old, new in e:
            for bag, toks in ((removed, old), (added, new)):
                for tok in toks:
                    bag.update(IDENTIFIER.findall(tok[1]))
    edits.sort()
    # Touched: an identifier whose count the change alters. Moving or
    # re-wrapping text that names it does not touch it.
    idents = {k for k in removed.keys() | added.keys() if removed[k] != added[k]}
    # An opaque change is never noise: a listed change without text stays opaque.
    return FileSummary(change.op, change.opaque, edits, idents)


@dataclass
class SideSummary:
    files: dict[tuple[str, str], FileSummary]  # (repo, path) -> substantive files only
    identifiers: set[str]
    opaque: list[str]  # "repo:path (reason)"


def summarize(
    repos: dict[str, dict[str, FileChange]],
    max_tokens: int = DEFAULT_MAX_ALIGN_TOKENS,
) -> SideSummary:
    files: dict[tuple[str, str], FileSummary] = {}
    idents: set[str] = set()
    opaque: list[str] = []
    for repo in sorted(repos):
        for path in sorted(repos[repo]):
            s = summarize_file(path, repos[repo][path], max_tokens)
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
    """Triage only: overlap of the words in the edited lines, sum(min) / sum(max), 0..1."""

    def bag(s: SideSummary) -> Counter:
        c: Counter = Counter()
        for key, f in s.files.items():
            for _, _, removed, added in f.edits:
                for sign, toks in (("-", removed), ("+", added)):
                    for _, text, _terminated in toks:
                        c.update((key, sign, w) for w in text.split())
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
