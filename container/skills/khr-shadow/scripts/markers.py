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
key. From a terminal reply (``complete`` or ``failed``: a failed publication
can still carry a published MR) we read the Draft MR links
(``- [repo](https://<host>/<path>/-/merge_requests/<iid>) — <action>``) from the
reply's last ``Draft merge requests:`` section, and the last ``Tests:``
section. Nothing here logs or returns a note body.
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
_TEST_LINE = re.compile(r"^- `.*`: (?P<result>[a-z_]+)(?: — .*)?$")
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


def _last_section(body: str, header: str) -> list[str]:
    lines = (body or "").splitlines()
    starts = [i for i, line in enumerate(lines) if line.strip() == header]
    if not starts:
        return []
    out = []
    for line in lines[starts[-1] + 1 :]:
        if not line.strip():
            break
        out.append(line)
    return out


@dataclass(frozen=True)
class MrLink:
    name: str
    project_path: str
    iid: int
    action: str


def parse_mr_links(body: str, host: str) -> tuple[list[MrLink], int]:
    """The Draft MR links on ``host``, and how many links were on another host or malformed."""
    links, foreign = [], 0
    section = "\n".join(_last_section(body, "Draft merge requests:"))
    for m in _MR_LINK.finditer(section):
        parts = urllib.parse.urlsplit(m.group("url"))
        path = parts.path.rstrip("/")
        hit = re.fullmatch(r"/(?P<project>.+)/-/merge_requests/(?P<iid>[0-9]+)", path)
        if parts.netloc != host or not hit or parts.query or ".." in path:
            foreign += 1
            continue
        links.append(
            MrLink(
                m.group("name"),
                urllib.parse.unquote(hit.group("project")),
                int(hit.group("iid")),
                m.group("action") or "created",
            )
        )
    return links, foreign


def parse_test_results(body: str) -> list[str]:
    """The result word of every line in the reply's last ``Tests:`` section."""
    results: list[str] = []
    for line in _last_section(body, "Tests:"):
        m = _TEST_LINE.match(line)
        if m:
            results.append(m.group("result"))
    return results


def tests_category(results: list[str]) -> str:
    """``fail`` if any failed, else ``pass`` if any passed, else ``infra``, else ``none``."""
    if "failed" in results:
        return "fail"
    if "passed" in results:
        return "pass"
    if any(r in ("infrastructure_error", "timeout") for r in results):
        return "infra"
    return "none"
