"""The source bot's reply markers and the facts read from its replies.

Every reply the source bot posts ends with a marker,
``<!-- khrbot:{kind}:{source_key} -->``, where the source key is one of:

- ``{deployment}:p{project}:issue-note:{note_id}``
- ``{deployment}:p{project}:issue-description:{issue_id}`` (a mention in an
  issue description; intake ignores those, so the shadow does too)
- ``{deployment}:p{project}:merge-request-discussion-note:{mr_iid}:{discussion}:{note_id}``

The daemon appends that marker at the very end of the note. Model-written
text (the summary, assumptions, a blocked reason) comes before it and may quote
marker-like strings, so only the **trailing** marker of a note counts
(``trailing_marker``); any other marker-like text in the body is ignored.

A pair is keyed by ``(project, trigger note id)``: the last number of a note
key. A terminal reply (``complete`` or ``failed``: a failed publication can
still carry a published MR) is read by ``read_reply``.

**The reply prose is untrusted.** The daemon's ``_success_reply`` writes, in
order: a status line, the model's summary and assumptions, the daemon's own
``Draft merge requests:`` section (one ``- [repo](url) — created|updated|
unchanged`` line per MR, or one fixed "None" line), publication failures, the
model's ``Reported limitation`` and controller incidents, and a ``Tests:``
section whose results the model reported. Model-written text therefore comes
both before and after the MR section and can imitate any of it. So:

- A repeated ``Draft merge requests:``, ``Tests:`` or ``Publication
  failures:`` header, a line in the MR section that is neither an MR link nor
  one of the daemon's two fixed "None" lines, any MR URL on the GitLab host
  outside the MR section, any MR link we cannot inspect (another host or
  scheme, a query, a malformed path; the authority is compared lower case
  without the default port), and any test-result line outside the ``Tests:``
  section are **conflicts**. The daemon renders each test as one line,
  ``- `{command}`: {result}[ — {details}]``, without escaping, and the
  ``Tests:`` section is the reply's last: after its header, every non-blank
  line up to the trailing marker must be exactly one such line with a known
  result and a single reading: every "`: " that could end the command is
  tried, and a line with more than one reading (or an unknown result) is a
  conflict; the search stops at a second reading. A multi-line command or
  detail, an unknown result, or any other line there is a conflict, so a
  result can never be dropped silently. A reply with a conflict decides
  nothing. Parsing is one linear pass, and a reply over ``MAX_REPLY_CHARS``
  is not parsed at all: it is a conflict.
- No change is only read from the daemon's fixed "None; Codex produced no
  committed repository changes." line with no MR URL anywhere in the reply.
- What is relied on beyond the text: the trailing marker (appended by the
  daemon), and for every MR link the GitLab MR itself (its author must be the
  source account; a ``created`` MR's branch must carry this request's
  topic-branch digest), checked when its diff is read.

Nothing here logs or returns a note body.
"""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass

KINDS = ("ack", "complete", "failed", "rejected", "partial")
TERMINAL = frozenset({"complete", "failed", "rejected"})

_SOURCE_KEY = (
    r"(?P<dep>[A-Za-z0-9._-]+):p(?P<pid>[0-9]+):(?:"
    r"issue-note:(?P<inote>[0-9]+)"
    r"|issue-description:(?P<desc>[0-9]+)"
    r"|merge-request-discussion-note:(?P<mr>[0-9]+):(?P<disc>[0-9a-f]+):(?P<mnote>[0-9]+))"
)
MARKER = re.compile(
    rf"<!-- khrbot:(?P<kind>{'|'.join(KINDS)}):(?P<key>{_SOURCE_KEY}) -->"
)
_MR_LINK = re.compile(
    r"^- \[(?P<name>[^\]\n]+)\]\((?P<url>https://[^)\s]+)\)(?:\s+—\s+(?P<action>[a-z-]+))?\s*$",
    re.MULTILINE,
)
_URL_REST = re.compile(r"[^\s)\]>\"'`]+")
_SCHEME_CHARS = frozenset(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+.-"
)
_SCHEME_WINDOW = 32  # a longer run before "://" is kept, cut: never inspectable


def find_urls(text: str) -> list[str]:
    """Every ``scheme://rest`` in the text, in one linear pass.

    Each "://" is found directly; the scheme is read backwards over at most
    ``_SCHEME_WINDOW`` characters (it starts at the first letter of that run),
    the rest forwards to whitespace or a closing bracket or quote, and the
    search continues after it. No position is retried, so the work is linear.
    """
    out: list[str] = []
    pos = 0
    while True:
        k = text.find("://", pos)
        if k == -1:
            return out
        start = k
        while start > max(pos, k - _SCHEME_WINDOW) and text[start - 1] in _SCHEME_CHARS:
            start -= 1
        while start < k and not ("a" <= text[start].lower() <= "z"):
            start += 1
        rest = _URL_REST.match(text, k + 3)
        if start == k or rest is None:
            pos = k + 3
            continue
        out.append(text[start : rest.end()])
        pos = rest.end()


TEST_RESULTS = frozenset(
    {"passed", "failed", "infrastructure_error", "timeout", "skipped", "not_run"}
)


@dataclass(frozen=True)
class Marker:
    kind: str
    source_key: str
    deployment: str
    project_id: int
    trigger: str  # "issue-note" | "issue-description" | "merge-request-discussion-note"
    note_id: int | None  # the trigger note id; None for a description trigger
    mr_iid: int | None
    discussion_id: str | None


def parse_markers(body: str) -> list[Marker]:
    out = []
    for m in MARKER.finditer(body or ""):
        if m.group("inote"):
            trigger, note = "issue-note", int(m.group("inote"))
        elif m.group("mnote"):
            trigger, note = "merge-request-discussion-note", int(m.group("mnote"))
        else:
            trigger, note = "issue-description", None
        out.append(
            Marker(
                kind=m.group("kind"),
                source_key=m.group("key"),
                deployment=m.group("dep"),
                project_id=int(m.group("pid")),
                trigger=trigger,
                note_id=note,
                mr_iid=int(m.group("mr")) if m.group("mr") else None,
                discussion_id=m.group("disc"),
            )
        )
    return out


_TRAILING = re.compile(MARKER.pattern + r"\s*\Z")


def trailing_marker(body: str) -> Marker | None:
    """The marker the daemon appended at the end of the note, if any."""
    text = body or ""
    m = _TRAILING.search(text[-512:])
    if not m:
        return None
    found = parse_markers(m.group(0))
    return found[0] if found else None


MR_HEADER = "Draft merge requests:"
TESTS_HEADER = "Tests:"
SINGLE_HEADERS = (MR_HEADER, TESTS_HEADER, "Publication failures:")
NO_CHANGE_LINE = "- None; Codex produced no committed repository changes."
NONE_LINES = frozenset(
    {NO_CHANGE_LINE, "- None confirmed yet; publication remains retryable."}
)


def _section_lines(lines: list[str], header: str) -> tuple[int, list[int]]:
    """How many times the header appears, and the indexes of its sections' lines.

    One pass: a section runs from a header to the next blank line or header,
    so every line belongs to at most one section and a repeated header can
    add evidence but never hide it, nor multiply work.
    """
    count, out, inside = 0, [], False
    for i, line in enumerate(lines):
        text = line.strip()
        if text == header:
            count += 1
            inside = True
        elif not text or text in SINGLE_HEADERS:
            inside = False
        elif inside:
            out.append(i)
    return count, out


@dataclass(frozen=True)
class MrLink:
    name: str
    project_path: str
    iid: int
    action: str


@dataclass
class ReplyEvidence:
    links: list[MrLink]
    foreign: int  # MR links in the section on another host, or malformed
    no_change: bool  # the daemon's fixed no-change line, and no MR URL anywhere
    tests: list[str]
    conflicts: list[str]


def authority(netloc: str, scheme: str = "https") -> str:
    """A URL authority as compared: lower case, without the scheme's default port."""
    n = netloc.lower()
    default = {"https": ":443", "http": ":80"}.get(scheme.lower(), "")
    return n[: -len(default)] if default and n.endswith(default) else n


def _mr_url(url: str, host: str) -> tuple[str, int] | None:
    """The (project path, iid) of an MR URL on ``host``; None for anything else.

    A URL that does not even parse (``urlsplit`` raises on a bad IPv6 host,
    say) is None too: the caller counts it as a link it cannot inspect.
    """
    try:
        parts = urllib.parse.urlsplit(url)
        _ = parts.port  # raises on a malformed port
    except ValueError:
        return None
    path = parts.path.rstrip("/")
    hit = re.fullmatch(r"/(?P<project>.+)/-/merge_requests/(?P<iid>[0-9]+)", path)
    if (
        parts.scheme.lower() != "https"
        or authority(parts.netloc, "https") != authority(host)
        or not hit
        or parts.query
        or parts.fragment
        or ".." in path
    ):
        return None
    return urllib.parse.unquote(hit.group("project")), int(hit.group("iid"))


# Beyond this a reply is not parsed: it decides nothing.
MAX_REPLY_CHARS = 256 * 1024


def read_reply(body: str, host: str) -> ReplyEvidence:
    """The artifacts and test results of a reply, and every way it contradicts itself.

    Linear in the reply and bounded by ``MAX_REPLY_CHARS``: every line is
    looked at a fixed number of times, and conflicts are a set.
    """
    body = body or ""
    if len(body) > MAX_REPLY_CHARS:
        return ReplyEvidence([], 0, False, [], ["the reply is too large to read"])
    lines = body.split("\n")
    conflicts: set[str] = set()
    counts = dict.fromkeys(SINGLE_HEADERS, 0)
    for line in lines:
        text = line.strip()
        if text in counts:
            counts[text] += 1
    for header, count in counts.items():
        if count > 1:
            conflicts.add(f"'{header}' appears more than once")
    links: list[MrLink] = []
    foreign = 0
    none_lines: list[str] = []
    mr_count, mr_lines = _section_lines(lines, MR_HEADER)
    for i in mr_lines:
        line = lines[i].rstrip()
        m = _MR_LINK.match(line)
        if m:
            hit = _mr_url(m.group("url"), host)
            if hit is None:
                foreign += 1
                continue
            links.append(
                MrLink(m.group("name"), hit[0], hit[1], m.group("action") or "created")
            )
        elif line in NONE_LINES:
            none_lines.append(line)
        else:
            conflicts.add("an unrecognized line in the MR section")
    if none_lines and links:
        conflicts.add("the MR section lists MRs and says none")
    section_urls = {(m.project_path.lower(), m.iid) for m in links}
    anywhere: set[tuple[str, int]] = set()
    for url in find_urls(body):
        if "merge_requests" not in url.lower():
            continue
        hit = _mr_url(url.rstrip(".,;:"), host)
        if hit is None:
            # Another host, another scheme, a query, a malformed path: an MR we
            # cannot inspect, so its effect cannot be shown equal to ours.
            conflicts.add("an MR link we cannot inspect")
        else:
            anywhere.add((hit[0].lower(), hit[1]))
    if foreign:
        conflicts.add("an MR link we cannot inspect")
    if anywhere - section_urls:
        conflicts.add("an MR link outside the MR section")
    # The Tests section runs from its (first) header to the trailing marker.
    first_tests = next(
        (i for i, line in enumerate(lines) if line.strip() == TESTS_HEADER), None
    )
    end = len(lines)
    if end and MARKER.fullmatch(lines[-1].strip()):
        end -= 1  # the daemon's marker line
    results: list[str] = []
    for i, line in enumerate(lines):
        readings = test_readings(line.rstrip())
        # Every known result read counts, so a failure can never hide.
        results += [r for r in readings if r in TEST_RESULTS]
        text = line.strip()
        in_tests = (
            first_tests is not None
            and first_tests < i < end
            and text
            and text not in SINGLE_HEADERS
        )
        if in_tests:
            if not (len(readings) == 1 and readings[0] in TEST_RESULTS):
                conflicts.add("an unrecognized line in the Tests section")
        elif readings:
            conflicts.add("a test result line outside the Tests section")
    no_change = (
        mr_count == 1 and none_lines == [NO_CHANGE_LINE] and not links and not anywhere
    )
    return ReplyEvidence(links, foreign, no_change, results, sorted(conflicts))


_RESULT_WORD = re.compile(r"[a-z_]+")


def test_readings(line: str) -> list[str]:
    """The results a daemon test line could carry, one per possible command end.

    The daemon writes ``- `{command}`: {result}[ — {details}]`` without
    escaping, so each "`: " in the line could end the command. A line is a
    clean test line only with exactly one reading, so the search stops at the
    second one (the line is then a conflict anyway). One pass, no copies: a
    result word ends before the next "`", so no character is read twice.
    """
    if not line.startswith("- `"):
        return []
    out: list[str] = []
    k = line.find("`: ", 3)
    while k != -1 and len(out) < 2:
        m = _RESULT_WORD.match(line, k + 3)
        if m and (m.end() == len(line) or line.startswith(" — ", m.end())):
            out.append(m.group(0))
        k = line.find("`: ", k + 1)
    return out


#: Results that leave a declared check without evidence: it never ran, or its
#: infrastructure failed. ``skipped`` is a deliberate choice and is not one of them.
UNVERIFIED_RESULTS = frozenset({"not_run", "infrastructure_error", "timeout"})


def tests_category(results: list[str]) -> str:
    """The tests evidence of one side, as one word.

    ``fail`` if any check failed. ``pass`` only if some check passed and every
    other one passed or was skipped. ``unverified`` if some passed but others
    never ran or hit an infrastructure error, so the passes do not cover what
    the job declared. ``infra`` if none passed and some hit infrastructure
    errors, else ``none``. Only ``pass`` against ``fail`` is a contradiction.
    """
    if "failed" in results:
        return "fail"
    if "passed" in results:
        if any(r in UNVERIFIED_RESULTS for r in results):
            return "unverified"
        return "pass"
    if any(r in ("infrastructure_error", "timeout") for r in results):
        return "infra"
    return "none"
