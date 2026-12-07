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
  conflict, while every known result it could carry still counts. A multi-line command or detail, an unknown result, or any other
  line there is a conflict, so a result can never be dropped silently. A reply with a conflict decides nothing.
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
_ANY_URL = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://[^\s)\]>\"'`]+")
_TEST_TAIL = re.compile(r"(?P<result>[a-z_]+)(?: — .*)?")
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


def _sections(lines: list[str], header: str) -> tuple[int, list[int]]:
    """How many times the header appears, and the indexes of every copy's lines.

    Every copy is read, so a repeated section can add evidence but never hide it.
    """
    starts = [i for i, line in enumerate(lines) if line.strip() == header]
    out = []
    for start in starts:
        for i in range(start + 1, len(lines)):
            if not lines[i].strip():
                break
            out.append(i)
    return len(starts), out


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


def read_reply(body: str, host: str) -> ReplyEvidence:
    """The artifacts and test results of a reply, and every way it contradicts itself."""
    lines = (body or "").split("\n")
    conflicts: list[str] = []
    for header in SINGLE_HEADERS:
        count = sum(1 for line in lines if line.strip() == header)
        if count > 1:
            conflicts.append(f"'{header}' appears {count} times")
    links: list[MrLink] = []
    foreign = 0
    none_lines: list[str] = []
    mr_count, mr_lines = _sections(lines, MR_HEADER)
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
            conflicts.append("an unrecognized line in the MR section")
    if none_lines and links:
        conflicts.append("the MR section lists MRs and says none")
    section_urls = {(m.project_path.lower(), m.iid) for m in links}
    anywhere: set[tuple[str, int]] = set()
    for url in _ANY_URL.findall(body or ""):
        if "merge_requests" not in url.lower():
            continue
        hit = _mr_url(url.rstrip(".,;:"), host)
        if hit is None:
            # Another host, another scheme, a query, a malformed path: an MR we
            # cannot inspect, so its effect cannot be shown equal to ours.
            conflicts.append("an MR link we cannot inspect")
        else:
            anywhere.add((hit[0].lower(), hit[1]))
    if foreign:
        conflicts.append("an MR link we cannot inspect")
    if anywhere - section_urls:
        conflicts.append("an MR link outside the MR section")
    tests_at = [i for i, line in enumerate(lines) if line.strip() == TESTS_HEADER]
    end = len(lines)
    if end and MARKER.fullmatch(lines[-1].strip()):
        end -= 1  # the daemon's marker line
    test_lines: set[int] = set()
    for start in tests_at:
        for i in range(start + 1, end):
            if lines[i].strip() and lines[i].strip() not in SINGLE_HEADERS:
                test_lines.add(i)
    results = []
    for i, line in enumerate(lines):
        readings = test_readings(line.rstrip())
        # Every reading's known result counts, so a failure can never hide.
        results += [r for r in readings if r in TEST_RESULTS]
        if i in test_lines:
            if not (len(readings) == 1 and readings[0] in TEST_RESULTS):
                conflicts.append("an unrecognized line in the Tests section")
        elif readings:
            conflicts.append("a test result line outside the Tests section")
    no_change = (
        mr_count == 1 and none_lines == [NO_CHANGE_LINE] and not links and not anywhere
    )
    return ReplyEvidence(links, foreign, no_change, results, sorted(set(conflicts)))


def test_readings(line: str) -> list[str]:
    """Every result a daemon test line could carry, one per possible command end.

    The daemon writes ``- `{command}`: {result}[ — {details}]`` without
    escaping, so each "`: " in the line could end the command. A line is a
    clean test line only with exactly one reading.
    """
    if not line.startswith("- `"):
        return []
    out = []
    k = line.find("`: ", 3)
    while k != -1:
        m = _TEST_TAIL.fullmatch(line[k + 3 :])
        if m:
            out.append(m.group("result"))
        k = line.find("`: ", k + 1)
    return out


def tests_category(results: list[str]) -> str:
    """``fail`` if any failed, else ``pass`` if any passed, else ``infra``, else ``none``."""
    if "failed" in results:
        return "fail"
    if "passed" in results:
        return "pass"
    if any(r in ("infrastructure_error", "timeout") for r in results):
        return "infra"
    return "none"
