"""Mention parsing for GitLab notes.

Rules (container/spines/khr/PORT.md, "Bounded-context rules"):

- The mention names the full account, case-insensitively. No word character or
  ``@`` comes before it. Whitespace, ``,``, ``:`` or the end of the line comes
  after it.
- Fenced code, quote lines (``>``) and inline code spans never match.
  - A fence opens with at most three spaces, then three or more backticks or
    tildes (a backtick fence's info string has no backtick). Only a line of the
    same character, at least as long as the opening run, with nothing after it
    but spaces, closes it. An unclosed fence runs to the end of the note.
  - An inline code span may cross lines inside one paragraph.
- The request is the rest of the line after the mention, plus every later line.
  Leading ``,`` and ``:`` and surrounding whitespace are stripped. Text before
  the mention is context, not request.
- An empty request is rejected.
- A request that starts with ``{`` must start with a ``{model=<alias>}`` block
  from a fixed alias set, followed by a command. Anything else is rejected.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Install config supplies the alias set. With none, every model block is rejected.
DEFAULT_MODEL_ALIASES: frozenset[str] = frozenset()
_FENCE_OPEN = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_INLINE_CODE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.DOTALL)


@dataclass(frozen=True)
class Mention:
    """A parsed command, or a rejection with a reason."""

    command: str | None
    model: str | None
    context: str
    rejected: str | None = None


def _fence_open(line: str) -> str | None:
    m = _FENCE_OPEN.match(line)
    if not m:
        return None
    run, info = m.group(1), m.group(2)
    if run[0] == "`" and "`" in info:
        return None
    return run


def _fence_closes(line: str, run: str) -> bool:
    pattern = r"^ {0,3}" + re.escape(run[0]) + "{" + str(len(run)) + r",}[ \t]*$"
    return re.match(pattern, line) is not None


def _blank(match: re.Match[str]) -> str:
    return re.sub(r"[^\n]", " ", match.group(0))


def masked_lines(body: str) -> list[str | None]:
    """Each line with code spans blanked, or None where a mention cannot count."""
    lines = body.replace("\r\n", "\n").split("\n")
    out: list[str | None] = [None] * len(lines)
    fence: str | None = None
    paragraph: list[int] = []

    def flush() -> None:
        if paragraph:
            text = "\n".join(lines[i] for i in paragraph)
            masked = _INLINE_CODE.sub(_blank, text).split("\n")
            for i, line in zip(paragraph, masked, strict=True):
                out[i] = line
            paragraph.clear()

    for index, line in enumerate(lines):
        if fence is not None:
            if _fence_closes(line, fence):
                fence = None
            continue
        opened = _fence_open(line)
        if opened:
            flush()
            fence = opened
            continue
        if not line.strip() or line.lstrip().startswith(">"):
            flush()
            continue
        paragraph.append(index)
    flush()
    return out


def _model_block(
    rest: str, aliases: frozenset[str]
) -> tuple[str, str | None, str | None]:
    """Split a leading ``{model=…}`` block. Returns (command, model, rejection)."""
    if not rest.startswith("{"):
        return rest, None, None
    block, sep, remainder = rest[1:].partition("}")
    if not sep:
        return rest, None, "invalid-model-block"
    key, equal, alias = block.strip().partition("=")
    alias = alias.strip()
    if key.strip() != "model" or not equal:
        return rest, None, "invalid-model-block"
    if alias not in aliases:
        return rest, alias or None, "unknown-model"
    if not remainder.strip():
        return "", alias, "empty-command"
    return remainder.strip(), alias, None


def parse_mention(
    body: str, account: str, model_aliases: frozenset[str] = DEFAULT_MODEL_ALIASES
) -> Mention | None:
    """Return the first eligible mention in ``body``, or None when there is none.

    ``account`` is the bare account name, without ``@``.
    """
    if not account or account.startswith("@"):
        raise ValueError("account must be a bare name without '@'")
    tag = re.compile(
        r"(?<![\w@])@" + re.escape(account) + r"(?=$|[\s,:])", re.IGNORECASE
    )
    lines = body.replace("\r\n", "\n").split("\n")
    for index, masked in enumerate(masked_lines(body)):
        if masked is None:
            continue
        match = tag.search(masked)
        if not match:
            continue
        line = lines[index]
        before = "\n".join([*lines[:index], line[: match.start()]]).strip()
        rest = "\n".join([line[match.end() :], *lines[index + 1 :]])
        rest = rest.lstrip().lstrip(",:").strip()
        if not rest:
            return Mention(None, None, before, rejected="empty-command")
        command, model, rejected = _model_block(rest, model_aliases)
        if rejected:
            return Mention(None, model, before, rejected=rejected)
        return Mention(command, model, before)
    return None
