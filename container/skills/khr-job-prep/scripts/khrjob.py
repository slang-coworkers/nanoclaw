"""Shared helpers for the khr job scripts (standard library only)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

MAX_INSTRUCTIONS_BYTES = 1024 * 1024
STATUS_MAX = 64

# The ASD-STE100 checker of the khr-ste-writing skill. The first path is fixed
# relative to these scripts (they resolve to /app/skills/<skill>/scripts in the
# container, and to container/skills/<skill>/scripts in the repository); the
# second is the container mount. There is no override and no way to skip it.
STE_CHECKER_PATHS = (
    Path(__file__).resolve().parents[2]
    / "khr-ste-writing"
    / "scripts"
    / "ste_check.py",
    Path("/app/skills/khr-ste-writing/scripts/ste_check.py"),
)
STE_SHOWN = 20  # findings listed in one refusal; the count names the rest
SteCheck = Callable[[str], "list[tuple[int, str]]"]


class JobError(RuntimeError):
    """A deterministic, reportable job failure."""


def load_ste_checker() -> SteCheck:
    """The skill's ``check_text``. A missing or broken checker fails closed."""
    for path in STE_CHECKER_PATHS:
        if not path.is_file():
            continue
        spec = importlib.util.spec_from_file_location("khr_ste_check", path)
        if spec is None or spec.loader is None:
            break
        module = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(module)
        except (Exception, SystemExit) as exc:  # any import failure fails closed
            raise JobError(f"the STE checker {path} does not load: {exc}") from exc
        check = getattr(module, "check_text", None)
        if callable(check):
            return check
        break
    raise JobError(
        "the STE writing checker (khr-ste-writing/scripts/ste_check.py) is missing "
        "or has no check_text; the khr-ste-writing skill must be installed, and "
        "the check is never skipped"
    )


# --- the khr enforcement adapter for the vendored STE checker ------------------
#
# An allowlist, so the checked text is exactly the text GitLab displays. Prose
# (report fields, commit bodies) may hold plain sentences, blank-line paragraph
# breaks, `- ` list items and inline code spans with matching backtick runs.
# Titles, commit subjects and status lines are one line of the same, without
# lists. Outside code spans and URLs, only a fixed set of characters is
# allowed (_PLAIN, plus references and numbers). Anything else is refused. Allowed text is then
# checked with code spans as a placeholder, wrapped lines joined per paragraph,
# and each finding mapped back to its source lines. The rendered note is checked
# against the exact grammar render_reply emits (note_findings).

MARKUP_HELP = (
    "prose fields allow plain sentences, `- ` lists and inline `code` only; "
    "put code in the diff"
)
# Used only to find code spans in an already-validated title (truncate_title).
CODE_SPAN = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")
# A bare URL is shown as itself only when it is a strict, plain token: it
# starts a line or follows whitespace or "(", has a host of dotted
# [A-Za-z0-9-] labels, and then holds only the characters of its path class
# ("_" is allowed after the host, never in it; a trailing "_" is trimmed and
# checked as prose). A
# URL-like text that fails this is not masked: the character allowlist and
# the "not a plain link" finding see it.
_URL_START = re.compile(r"https?://")
_URL = re.compile(
    r"https?://[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+(?:[/:?#][A-Za-z0-9/._%:@!$'(),;=?#-]*)?"
)
_URL_TRAIL = ".,:;!?_'\""
# GitLab rewrites a URL with one of these path segments into reference text or
# a title, so it is not shown as itself.
_URL_ITEM_SEGMENTS = frozenset(
    (
        "-",
        "issues",
        "merge_requests",
        "milestones",
        "wikis",
        "epics",
        "snippets",
        "work_items",
        "commit",
        "commits",
        "compare",
        "labels",
        "designs",
        "alert_management",
        "environments",
        "packages",
        "releases",
        "tags",
        "iterations",
        "vulnerabilities",
    )
)
URL_HELP = (
    "write a GitLab item as a short reference (#123, !45, group/project#123) "
    "or put the URL in backticks"
)
# A user or group mention; shown as itself and counted as one word.
_MENTION_SEG = r"[A-Za-z0-9_](?:[A-Za-z0-9_.-]*[A-Za-z0-9_])?"
_MENTION = re.compile(rf"(?<![\w@])@{_MENTION_SEG}(?:/{_MENTION_SEG})*")
# Identity trailers of a commit message: metadata, not prose.
_IDENTITY_TRAILER = re.compile(
    r"(Signed-off-by|Co-authored-by|Co-Authored-By|Reviewed-by|Acked-by"
    r"|Tested-by|Reported-by): (?P<name>[^<>]{1,100}) "
    r"<[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+>"
)
_NAME_PUNCT = frozenset(" .'’-")


def _identity_trailer(line: str) -> bool:
    """A known identity trailer whose name is letters, marks, numbers and . ' - ."""
    m = _IDENTITY_TRAILER.fullmatch(line)
    if not m:
        return False
    name = m.group("name")
    cat = unicodedata.category
    return (
        name == name.strip()
        and cat(name[0])[0] in "LN"
        and all(cat(ch)[0] in "LMN" or ch in _NAME_PUNCT for ch in name)
    )


# A URL candidate: the maximal non-whitespace run from a scheme or `www.`.
_URL_CANDIDATE = re.compile(r"(?:https?://|ftp://|www\.)\S*")


def _url_tokens(text: str) -> list[tuple[int, int, str]]:
    """(start, end, kind) of each URL candidate in ``text``.

    ``kind`` is "plain" for a strict plain link (then ``end`` excludes the
    trailing punctuation that the autolink does not take), "scheme" for an
    ftp:// or www. link, and "not plain" for anything else (then the span is
    the whole candidate, which is never masked).
    """
    spans = []
    for m in _URL_CANDIDATE.finditer(text):
        a, cand = m.start(), m.group()
        if not cand.startswith("http"):
            spans.append((a, m.end(), "scheme"))
            continue
        url = cand
        while url and (
            url[-1] in _URL_TRAIL
            or (url[-1] == ")" and url.count(")") > url.count("("))
        ):
            url = url[:-1]
        plain = (
            "`" not in cand
            and bool(_URL.fullmatch(url))
            and (a == 0 or text[a - 1] in " (")
        )
        spans.append((a, a + len(url), "plain") if plain else (a, m.end(), "not plain"))
    return spans


def _bare_urls(text: str) -> list[tuple[int, int]]:
    """(start, end) of each plain bare URL."""
    return [(a, b) for a, b, kind in _url_tokens(text) if kind == "plain"]


def _sub_urls(text: str, repl: str) -> str:
    for a, b in reversed(_bare_urls(text)):
        text = text[:a] + repl + text[b:]
    return text


_URL_NOT_PLAIN = "the URL is not a plain link; put it in backticks"
_URL_SCHEME = "an ftp:// or www. link: use an https:// URL or put it in backticks"
# Expanding references, checked also inside backticks in a commit message.
_EXPANDING = re.compile(r"(?:[#!&%]|GL-)\d+\+")
# GitLab turns `:name:` into an emoji, also inside a URL; a literal emoji is refused.
# Same boundary as GitLab's emoji filter: no letter, digit or ':' on either side,
# so 12:30:00 and vk::raii::Device are not emoji.
_EMOJI = re.compile(r"(?<![A-Za-z0-9:]):[A-Za-z0-9_+-]+:(?![A-Za-z0-9:])")


def _item_url(url: str) -> bool:
    """A URL that GitLab rewrites into reference text or a title."""
    path = url.split("://", 1)[1].partition("/")[2]
    path = re.split(r"[?#]", path, maxsplit=1)[0]
    return bool(_URL_ITEM_SEGMENTS & set(path.split("/")))


def _url_errors(text: str) -> list[str]:
    why = []
    for a, b, kind in _url_tokens(text):
        url = text[a:b]
        if kind == "scheme":
            why.append(_URL_SCHEME)
            continue
        if kind == "not plain":
            why.append(_URL_NOT_PLAIN)
        if "+" in url:
            why.append(f"a URL with a `+` (GitLab expands it): {URL_HELP}")
        if _item_url(url):
            why.append(f"a URL of a GitLab item (GitLab shows a title): {URL_HELP}")
    return why


# Checked on the content after the indentation and any `- ` marker.
_START_RULES = (
    (re.compile(r"#{1,6}(\s|$)"), "a heading"),
    (re.compile(r">"), "a quote"),
    (re.compile(r"/"), "a line that starts with / (a GitLab quick action)"),
    (
        re.compile(r"(\d+[.)]|[+*-])(\s|$)"),
        "a nested list or a list marker other than `- `",
    ),
    (re.compile(r"(=+|-+)\s*$"), "a heading underline or rule"),
    (re.compile(r"(`{3,}|~{3,}|-{3,})"), "a code fence or rule"),
    (re.compile(r":(\s|$)"), "a description list"),
    (re.compile(r"\s"), "extra space after the list marker"),
)
# An issue or MR reference shows as itself (no `+` expansion after it).
_REFERENCE = re.compile(
    r"(?<![\w./-])(?:[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*)?[#!][0-9]+(?![+A-Za-z0-9])"
)
# Numbers and versions are one word each: 1.3.280, v1.4, 0x1F, 12.5%, -1.0, +2.
_NUMBER = re.compile(
    r"(?<![\w.%+-])[+-]?(?:0[xX][0-9A-Fa-f]+|[vV]?\d+(?:\.\d+)*%?)(?![\w%+])"
)
# Outside code spans, URLs, references and numbers, only these characters.
_PLAIN = frozenset(" .,;:?!'\"()/-@\u2018\u2019\u201c\u201d\u2026")
_CHAR_NAMES = {
    "<": "HTML or tag-like text",
    ">": "HTML or tag-like text",
    "&": "an HTML entity",
    "*": "emphasis",
    "_": "emphasis",
    "~": "emphasis",
    "|": "a table",
    "[": "a link or image",
    "]": "a link or image",
    "$": "math",
    "{": "inline-diff markup",
    "}": "inline-diff markup",
    "+": "a reference that GitLab expands",
    "%": "a milestone reference",
    "#": "a reference or heading",
    "\t": "a tab",
}
# Code-span delimiter runs: GitLab shows longer runs as plain text.
_MAX_TICKS, _MAX_TITLE_TICKS = 3, 1
# check_text skips a line that starts with one of these; none may reach it.
_CHECKER_SKIPS = ("#", "|", ">", "<", "```", "---")


# An underscore without a letter or digit on both sides.
_EDGE_UNDERSCORE = re.compile(r"(?<![A-Za-z0-9])_|_(?![A-Za-z0-9])")
# Before a masked token, the end of a sentence (or the start of the text).
_SENTENCE_START = re.compile(r"(?:^|[.!?]\s+)$")


def _mask(rx: re.Pattern[str], word: str, text: str) -> str:
    """Replace each match of ``rx`` with ``word``, one word for the checker.

    The word is in capitals where a sentence starts, so the checker still
    splits sentences there. Capitals, not a capital initial: the noun-cluster
    rule counts only ``Xxx`` words, so ``NUM Vulkan Memory Model`` adds no
    cluster. Elsewhere the word stays lowercase.
    """

    def repl(m: re.Match[str]) -> str:
        start = _SENTENCE_START.search(text[: m.start()])
        return word.upper() if start else word

    return rx.sub(repl, text)


def _plain_errors(raw: str) -> list[str]:
    """Reasons to refuse ``raw``, the text of a line outside code spans."""
    why = _url_errors(raw)
    if _EMOJI.search(raw):
        why.append("an emoji shortcode (:name:)")
    rest = _sub_urls(raw, " ")
    # Markdown runs before GitLab links a mention or reference, so an
    # underscore at a segment edge in one is still emphasis.
    for rx in (_MENTION, _REFERENCE):
        if any(_EDGE_UNDERSCORE.search(m.group()) for m in rx.finditer(rest)):
            why.append(f"the character '_': {_CHAR_NAMES['_']}")
    rest = _MENTION.sub(" ", rest)
    rest = _REFERENCE.sub(" ", rest)
    rest = _NUMBER.sub(" ", rest)
    for ch in dict.fromkeys(rest):
        if not (ch.isalnum() or ch in _PLAIN):
            name = _CHAR_NAMES.get(ch, "a character outside the allowlist")
            why.append(f"the character {ch!r}: {name}")
    return why


def _scan_line(line: str, lists: bool, title: bool) -> tuple[list[str], bool, str]:
    """(reasons the line is refused, whether it is a `- ` item, visible text).

    The visible text has each code span as the placeholder `x` and no list marker.
    """
    why: list[str] = []
    content = line.lstrip(" \t")
    lead = line[: len(line) - len(content)]
    if "\t" in lead:
        why.append("a tab in the indentation")
    elif len(lead) >= 4:
        why.append("indented code")
    item = content.startswith("- ") or content == "-"
    if item:
        if not lists:
            why.append("a list item")
        elif lead:
            why.append("a nested list (only top-level `- ` items)")
        content = content[2:]
    # Only an item can have space here; the rest were stripped above.
    why += [w for rx, w in _START_RULES if rx.match(content)]
    most = _MAX_TITLE_TICKS if title else _MAX_TICKS
    # A URL candidate is scanned first: a code span never starts inside one.
    urls = {m.start(): m.end() for m in _URL_CANDIDATE.finditer(content)}
    visible, outside = [], []
    i = 0
    while i < len(content):
        if i in urls:
            visible.append(content[i : urls[i]])
            outside.append(content[i : urls[i]])
            i = urls[i]
            continue
        ch = content[i]
        if ch == "\\":
            why.append("a backslash escape")
            i += 2
            continue
        if ch != "`":
            visible.append(ch)
            outside.append(ch)
            i += 1
            continue
        j = i
        while j < len(content) and content[j] == "`":
            j += 1
        n = j - i
        if n > most:
            why.append(
                f"a run of {n} backticks (code spans use 1 to {most})"
                if most > 1
                else "a run of two or more backticks (titles allow single-backtick code)"
            )
            i = j
            continue
        k = j
        while True:
            k = content.find("`" * n, k)
            if k < 0:
                break
            e = k
            while e < len(content) and content[e] == "`":
                e += 1
            if e - k == n:
                break
            k = e
        if k < 0:
            why.append("an unmatched backtick")
            i = j
            continue
        if title and "`" in content[j:k]:
            # GitLab's title filter pairs single backticks: text between inner
            # backticks shows as prose.
            why.append("a backtick inside a title code span")
            i = k + n
            continue
        visible.append(" `x` ")
        outside.append(" ")
        i = k + n
    why += _plain_errors("".join(outside))
    return list(dict.fromkeys(why)), item, "".join(visible)


def _markup_errors(
    label: str, lines: list[str], first_line: int, lists: bool, title: bool = False
) -> tuple[list[str], list[tuple[bool, str]]]:
    errs: list[str] = []
    scanned: list[tuple[bool, str]] = []
    for n, line in enumerate(lines, first_line):
        why, item, visible = _scan_line(line, lists, title)
        errs += [
            f"{label} line {n}: disallowed markup ({w}): {MARKUP_HELP}" for w in why
        ]
        scanned.append((item, visible))
    return errs, scanned


def _visible(text: str) -> str:
    text = " ".join(text.split())
    for a, b in reversed(_bare_urls(text)):
        start = _SENTENCE_START.search(text[:a])
        text = text[:a] + ("URL" if start else "url") + text[b:]
    text = _mask(_MENTION, "user", text)
    text = _mask(_REFERENCE, "ref", text)
    text = _mask(_NUMBER, "num", text)
    if text.startswith(_CHECKER_SKIPS):
        # The allowlist makes this impossible; never let the checker skip text.
        raise JobError(f"internal: normalized text starts with markup: {text[:40]!r}")
    return text


def _run(check: SteCheck, label: str, blocks: list[tuple[str, int, int]]) -> list[str]:
    """Run the checker on one line per block and map findings to source lines."""
    lines: list[str] = []
    where: list[tuple[int, int]] = []
    for text, first, last in blocks:
        visible = _visible(text)
        if not visible:
            continue
        if lines:
            lines.append("")
            where.append((first, first))
        lines.append(visible)
        where.append((first, last))
    out = []
    for n, msg in check("\n".join(lines) + "\n"):
        first, last = where[min(n, len(where)) - 1]
        at = f"line {first}" if first == last else f"lines {first}-{last}"
        out.append(f"{label} {at}: {msg}")
    return out


def _split_lines(text: str) -> list[str]:
    return text.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def ste_findings(
    check: SteCheck, label: str, text: str, first_line: int = 1
) -> list[str]:
    """Allowlist errors, or else ASD-STE100 findings, in prose ``text``.

    Each is ``<label> line N: ...`` (or ``lines N-M`` for a wrapped paragraph),
    counting ``first_line`` for the first line of ``text``. ``check`` (from
    ``load_ste_checker``) runs without a glossary: khr has none.
    """
    lines = _split_lines(text)
    errs, scanned = _markup_errors(label, lines, first_line, lists=True)
    if errs:
        return errs
    blocks: list[tuple[str, int, int]] = []
    cur: list[Any] | None = None
    for n, (item, visible) in enumerate(scanned, first_line):
        stripped = visible.strip()
        if (not stripped or item) and cur is not None:
            blocks.append((" ".join(cur[0]), cur[1], cur[2]))
            cur = None
        if not stripped:
            continue
        if cur is None:
            cur = [[stripped], n, n]
        else:
            cur[0].append(stripped)
            cur[2] = n
    if cur is not None:
        blocks.append((" ".join(cur[0]), cur[1], cur[2]))
    return _run(check, label, blocks)


def ste_title_findings(check: SteCheck, label: str, text: str) -> list[str]:
    """The same for a one-line title (Draft MR title, commit subject, status line)."""
    lines = _split_lines(text.strip())
    if len(lines) > 1:
        return [f"{label}: a title is one line: {MARKUP_HELP}"]
    errs, scanned = _markup_errors(label, lines, 1, lists=False, title=True)
    return errs or _run(check, label, [(scanned[0][1], 1, 1)])


def commit_message_findings(check: SteCheck, sha: str, message: str) -> list[str]:
    """A full commit message: the subject as a title, the body as prose.

    In the final paragraph, known identity trailers (``Signed-off-by: Name
    <email>`` and the like) are metadata and are not checked. Every other line,
    trailer-shaped or not, is prose.
    """
    lines = _split_lines(message.strip("\n"))
    k = next((i for i, line in enumerate(lines) if not line.strip()), len(lines))
    body = lines[k:]
    last = max((i for i, line in enumerate(body) if not line.strip()), default=-1)
    if last >= 0:
        body = body[: last + 1] + [
            "" if _identity_trailer(line) else line
            for line in body[last + 1 :]
        ]
    label = f"commit {sha[:12]}"
    return (
        _commit_reference_errors(label, lines[:k] + body)
        + ste_title_findings(check, f"{label} subject", " ".join(lines[:k]))
        + ste_findings(check, f"{label} message", "\n".join(body), k + 1)
    )


def _commit_reference_errors(label: str, lines: list[str]) -> list[str]:
    """GitLab renders a commit message without Markdown: backticks protect nothing.

    So expanding references and GitLab item URLs are refused in the whole
    message, also inside code spans. The word rules still skip code spans.
    """
    errs = []
    for n, line in enumerate(lines, 1):
        why = []
        if _EXPANDING.search(line):
            why.append("a reference that GitLab expands")
        if _EMOJI.search(line):
            why.append("an emoji shortcode (:name:)")
        for url in re.findall(r"https?://[^\s`]+", line):
            if "+" in url or _item_url(url):
                why.append("a URL of a GitLab item")
        errs += [
            f"{label} line {n}: {w}, also inside backticks: a commit message has "
            "no Markdown; write a GitLab item as a short reference (#123, !45, "
            "group/project#123) without a `+`"
            for w in dict.fromkeys(why)
        ]
    return errs


#: The source bot's reply kind (its marker's kind) for each job outcome status.
#: Nothing is published for a status other than ``complete``, so every other
#: status that is not ``no-change`` is a failure before completion.
REPLY_KIND = {
    "complete": "complete",
    "no-change": "complete",
    "complete-with-incidents": "failed",
    "blocked": "failed",
    "rejected": "rejected",
}
#: The kinds of a terminal reply: one per request, from either bot.
TERMINAL_KINDS = ("complete", "failed", "rejected")
DRY_RUN_TAIL = " (dry run: nothing was published)"
_SHORT_ID = r"p[0-9]+-i[0-9]+-(?:mr-)?note-[0-9]+"
_HEADER = re.compile(
    rf"khrbot job `{_SHORT_ID}` (?:completed\.|failed before completion:)"
)
# How render_reply shows each check result: no underscores in displayed text.
CHECK_RESULT_TEXT = {
    "passed": "passed",
    "failed": "failed",
    "infrastructure_error": "infrastructure error",
    "timeout": "timeout",
    "skipped": "skipped",
    "not_run": "not run",
}
_CHECK_RESULTS = "|".join(CHECK_RESULT_TEXT.values())
_SECTION_ORDER = (
    "Changes",
    "Would publish",
    "Checks",
    "Assumptions",
    "Problems found by the finish step",
    "Blocked",
)
_LABEL = re.compile(r"^\*\*([A-Za-z ]+):\*\*$")
_CODE = r"`[^`\n]+`"
_CHANGE_ITEM = re.compile(
    rf"^- {_CODE}: (?:Draft )?MR from {_CODE}, \d+ commit\(s\)\.$"
)
_CHECK_ITEM = re.compile(rf"^- {_CODE}: ({_CHECK_RESULTS})( \(unverified\))?$")


def note_findings(
    check: SteCheck,
    label: str,
    text: str,
    publish_form: bool = True,
    header: str | None = None,
) -> list[str]:
    """Check a rendered reply or note against the exact grammar render_reply emits.

    The first line is the source bot's job line (``reply_header``); with
    ``header``, exactly that line. The fixed labels, list items and code spans
    must be the template's own; the embedded prose must pass the allowlist.
    Anything else is refused. The note is then checked line for line, with the
    labels' bold markers removed.
    """
    lines = _split_lines(text.rstrip("\n"))
    tail = "" if publish_form else DRY_RUN_TAIL
    errs: list[str] = []

    def bad(n: int, why: str) -> None:
        errs.append(
            f"{label} line {n}: {why}; the note does not match the finish template"
        )

    plain = list(lines)
    if publish_form:
        first: str | None = lines[0]
    else:
        first = lines[0].removesuffix(tail) if lines[0].endswith(tail) else None
    if first is None or not (
        first == header if header is not None else _HEADER.fullmatch(first)
    ):
        bad(1, "the first line is not the job line for this request")
    allowed = [
        s
        for s in _SECTION_ORDER
        if s != ("Would publish" if publish_form else "Changes")
    ]
    section, item, seen = "summary", False, -1
    for i in range(1, len(lines)):
        line, n = lines[i], i + 1
        m = _LABEL.match(line)
        if m:
            name = m.group(1)
            if name not in allowed or allowed.index(name) <= seen:
                bad(n, f"unexpected label {name!r}")
            else:
                seen = allowed.index(name)
            plain[i] = f"{name}:"
            section, item = name, False
            continue
        if section == "summary" or section == "Blocked" or not line.strip():
            continue
        if (
            line.startswith("  ")
            and item
            and section in ("Changes", "Would publish", "Assumptions")
        ):
            plain[i] = line[2:]  # an item's own prose, indented by the template
            continue
        if section in ("Changes", "Would publish"):
            item = bool(_CHANGE_ITEM.match(line))
        elif section == "Checks":
            item = bool(_CHECK_ITEM.match(line))
        else:
            item = line.startswith("- ")
        if not item:
            bad(n, f"a line that is not a {section} item")
    return errs or ste_findings(check, label, "\n".join(plain))


def truncate_title(text: str, limit: int) -> str:
    """Cut ``text`` to at most ``limit`` characters, never inside a code span.

    The cut is the last whitespace outside every code span; without one, the
    last position outside every code span.
    """
    text = text.strip()
    if len(text) <= limit:
        return text
    spans = [m.span() for m in CODE_SPAN.finditer(text)]

    def outside(c: int) -> bool:
        return not any(a < c < b for a, b in spans)

    cuts = [c for c in range(limit, 0, -1) if outside(c)]
    spaced = [c for c in cuts if text[c].isspace()]
    cut = (spaced or cuts or [0])[0]
    return text[:cut].rstrip(" ,;:-")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


# Command-scope config outranks repository-local config (same set as khr-deps).
HARDENED_CONFIG = (
    ("core.hooksPath", "/dev/null"),
    ("core.fsmonitor", "false"),
    ("credential.helper", ""),
)


def git_env() -> dict[str, str]:
    """Environment for every job git call: no prompts, no repository-chosen commands.

    - a missing object fails instead of a partial-clone lazy fetch (which runs a
      repository-configured upload-pack command);
    - replacement refs are ignored (they can turn a blob into a signed commit);
    - no hooks, fsmonitor, credential helpers or askpass; https and local only.
    """
    env = {
        **os.environ,
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_ASKPASS": "/bin/false",
        "GIT_ALLOW_PROTOCOL": "https:file",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
    }
    n = int(env.get("GIT_CONFIG_COUNT", "0") or "0")
    for key, value in HARDENED_CONFIG:
        env[f"GIT_CONFIG_KEY_{n}"] = key
        env[f"GIT_CONFIG_VALUE_{n}"] = value
        n += 1
    env["GIT_CONFIG_COUNT"] = str(n)
    return env


def _config(repo: Path | str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(repo), "config", *args],
        capture_output=True,
        text=True,
        env=git_env(),
        check=False,
    )


def reject_filters(repo: Path | str) -> None:
    """Refuse a repository whose own config sets git filters (checkout and status run them).

    Only repository-controlled config counts: ``--local``, plus ``--worktree`` when
    ``extensions.worktreeConfig`` enables a per-worktree file (git refuses
    ``--worktree`` on a linked worktree otherwise). Includes are followed
    explicitly, since git turns them off when a scope is named. An install-level
    filter in the image's global config, such as git-lfs, is trusted.
    """
    pattern = r"^filter\..*\.(clean|process|smudge)$"
    scopes = ["--local"]
    ext = _config(repo, "--local", "--includes", "--bool", "extensions.worktreeConfig")
    if ext.returncode == 0 and ext.stdout.strip() == "true":
        scopes.append("--worktree")
    elif ext.returncode not in (0, 1):
        raise JobError(f"{repo}: could not read git config")
    for scope in scopes:
        r = _config(repo, scope, "--includes", "--get-regexp", pattern)
        if r.returncode != 1:  # 1 = no such configuration; anything else fails closed
            raise JobError(f"{repo}: git filters are not supported in job repositories")


def git(repo: Path | str, *args: str, check: bool = True) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        env=git_env(),
        check=False,
    )
    if check and result.returncode != 0:
        raise JobError(
            f"git {' '.join(args[:3])} failed: {result.stderr.strip()[:300]}"
        )
    return result.stdout.strip()


def git_bytes(repo: Path | str, *args: str) -> bytes:
    """Raw git output (no stripping), for blob contents whose bytes are hashed."""
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        env=git_env(),
        check=False,
    )
    if result.returncode != 0:
        raise JobError(
            f"git {' '.join(args[:3])} failed: {result.stderr.decode(errors='replace').strip()[:300]}"
        )
    return result.stdout


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise JobError(f"missing {path.name}") from exc
    except json.JSONDecodeError as exc:
        raise JobError(f"{path.name} is not valid JSON: {exc}") from exc


def write_json(path: Path, data: Any, mode: int = 0o640) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.chmod(mode)
    tmp.replace(path)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def journal_path(job_root: Path) -> Path:
    """The group-level journal of would-be publications (local only, never pushed)."""
    return job_root.parent.parent / "khr-journal.jsonl"


def read_journal(job_root: Path) -> list[dict[str, Any]]:
    path = journal_path(job_root)
    if not path.exists():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def append_journal(job_root: Path, entry: dict[str, Any]) -> None:
    with journal_path(job_root).open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True) + "\n")


def change_set_key(request: dict[str, Any]) -> str:
    return f"p{request['project_id']}:{request['kind']}:{request['iid']}"


# --- branch names: the source bot's own, so its MRs and ours are one change set ---

#: The source deployment's id. It is part of every job's source key and branch
#: name, so the install keeps it (manifest ``deploymentId``) to stay continuous
#: with the source bot's branches.
DEFAULT_DEPLOYMENT = "khrbot-production"
_DEPLOYMENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_DISCUSSION_ID = re.compile(r"^[0-9a-f]{1,64}$")
#: The shape of every khrbot branch name (a deployment id can hold dashes).
BRANCH = re.compile(
    r"^codex/khrbot-[A-Za-z0-9][A-Za-z0-9._-]{0,63}"
    r"-p[0-9]{1,12}-i[0-9]{1,12}-(?:mr-)?note-[0-9]{1,15}-[0-9a-f]{12}$"
)


def deployment_id(manifest: dict[str, Any]) -> str:
    dep = manifest.get("deploymentId", DEFAULT_DEPLOYMENT)
    if not isinstance(dep, str) or not _DEPLOYMENT.match(dep):
        raise JobError("manifest deploymentId is malformed")
    return dep


def _note_fields(request: dict[str, Any]) -> tuple[str, int, int, int]:
    kind, pid = request.get("kind"), request.get("project_id")
    iid, note = request.get("iid"), request.get("note_id")
    ids = (pid, iid, note)
    if kind not in ("issue", "mr") or not all(
        isinstance(v, int) and not isinstance(v, bool) and v > 0 for v in ids
    ):
        raise JobError("the request has no valid note target and trigger note id")
    return str(kind), int(pid), int(iid), int(note)  # type: ignore[arg-type]


def source_key(request: dict[str, Any], deployment: str) -> str:
    """The source bot's job id for the request's trigger note."""
    kind, pid, iid, note = _note_fields(request)
    if kind == "issue":
        return f"{deployment}:p{pid}:issue-note:{note}"
    disc = request.get("discussion_id")
    if not isinstance(disc, str) or not _DISCUSSION_ID.match(disc):
        raise JobError("an MR request has no valid discussion id")
    return f"{deployment}:p{pid}:merge-request-discussion-note:{iid}:{disc}:{note}"


def short_id(request: dict[str, Any]) -> str:
    """The id users see: ``p<P>-i<IID>-note-<N>``, or ``p<P>-i<IID>-mr-note-<N>``."""
    kind, pid, iid, note = _note_fields(request)
    return f"p{pid}-i{iid}-{'mr-' if kind == 'mr' else ''}note-{note}"


def reply_header(request: dict[str, Any], status: str) -> str:
    """The first line of a job's final reply, as the source bot writes it."""
    if status not in REPLY_KIND:
        raise JobError(f"unknown job status {status!r}")
    end = "completed." if REPLY_KIND[status] == "complete" else "failed before completion:"
    return f"khrbot job `{short_id(request)}` {end}"


def reply_marker(kind: str, key: str) -> str:
    """The source bot's trailing reply marker: one per reply kind and source key."""
    return f"<!-- khrbot:{kind}:{key} -->"


def topic_branch(request: dict[str, Any], deployment: str) -> str:
    """The branch of a job's new work: the same name in each repository it changes."""
    digest = sha256(source_key(request, deployment).encode())[:12]
    return f"codex/khrbot-{deployment}-{short_id(request)}-{digest}"


def branch_thread(branch: Any, deployment: str) -> str | None:
    """The thread of the job that made ``branch``, as ``change_set_key`` names it.

    None when ``branch`` is not a job branch of ``deployment``. An issue job's
    name is checked in full: its digest needs only the note id. An MR job's
    digest also needs its discussion id, so only its prefix is.
    """
    if not isinstance(branch, str) or not BRANCH.match(branch):
        return None
    m = re.fullmatch(
        rf"codex/khrbot-{re.escape(deployment)}-p([1-9][0-9]*)-i([1-9][0-9]*)-"
        r"(mr-)?note-([0-9]+)-([0-9a-f]{12})",
        branch,
    )
    if m is None:
        return None
    pid, iid = int(m.group(1)), int(m.group(2))
    if m.group(3):
        return f"p{pid}:mr:{iid}"
    key = f"{deployment}:p{pid}:issue-note:{int(m.group(4))}"
    if sha256(key.encode())[:12] != m.group(5):
        return None
    return f"p{pid}:issue:{iid}"


def thread_branch(branch: Any, deployment: str, pid: int, kind: str, iid: int) -> bool:
    """Whether ``branch`` is the branch of a job made on the thread (pid, kind, iid)."""
    return branch_thread(branch, deployment) == f"p{pid}:{kind}:{iid}"


def change_set_threads(
    start: set[str], mrs: list[tuple[str | None, int, int]]
) -> set[str]:
    """The threads whose MRs make one change set with the threads in ``start``.

    ``mrs`` are the bot account's MRs as ``(thread, project id, iid)``, the
    thread being that of the request that made the MR (None when unknown). The
    source bot keeps one change set for an issue and every MR of it: a follow-up
    on the issue or on any of its MRs continues them all. So each bot MR joins
    two threads into one set: the thread that made it, and its own MR thread
    (``p<project>:mr:<iid>``), where requests on that MR are made.
    """
    threads = set(start)
    while True:
        more: set[str] = set()
        for made, p, i in mrs:
            own = f"p{p}:mr:{i}"
            if made in threads:
                more.add(own)
            if own in threads and made is not None:
                more.add(made)
        more -= threads
        if not more:
            return threads
        threads |= more
