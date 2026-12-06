"""Mention parsing for GitLab notes.

Rules (container/spines/khr/PORT.md, "Bounded-context rules"):

- The mention names the full account, case-insensitively. No word character or
  ``@`` comes before it. Whitespace, ``,``, ``:`` or the end of the line comes
  after it.
- Lines inside fenced code (``` or ~~~), quote lines (``>``) and inline code
  spans never match.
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
_INLINE_CODE_RE = re.compile(r"(`+)(.+?)\1(?!`)")


@dataclass(frozen=True)
class Mention:
    """A parsed command, or a rejection with a reason."""

    command: str | None
    model: str | None
    context: str
    rejected: str | None = None


def _mask_inline_code(line: str) -> str:
    return _INLINE_CODE_RE.sub(lambda m: " " * len(m.group(0)), line)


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
    in_fence = False
    for index, line in enumerate(lines):
        stripped = line.lstrip()
        if stripped.startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence or stripped.startswith(">"):
            continue
        match = tag.search(_mask_inline_code(line))
        if not match:
            continue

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
