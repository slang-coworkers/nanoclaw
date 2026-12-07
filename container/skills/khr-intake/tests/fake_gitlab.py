"""A canned, read-only GitLab for tests. Every value here is invented."""

from __future__ import annotations

import urllib.parse
from dataclasses import dataclass
from typing import Any

from gitlab_read import GitLabError


@dataclass
class Status:
    """A route that answers with an HTTP error."""

    code: int
    retry_after: int | None = None


class FakeGitLab:
    """Maps ``path`` or ``path?k=v&...`` (sorted, without paging) to a response.

    A route value may be a body, a ``Status``, or a callable returning either.
    An unknown route answers 404. The transport only ever receives a URL, so a
    test can see every request and its method is always GET.
    """

    def __init__(self, routes: dict[str, Any], page_size: int = 2):
        self.routes = routes
        self.page_size = page_size
        self.requests: list[str] = []

    def paths(self) -> list[str]:
        return [urllib.parse.urlsplit(u).path for u in self.requests]

    def __call__(self, url: str) -> tuple[Any, dict[str, str]]:
        self.requests.append(url)
        parts = urllib.parse.urlsplit(url)
        query = dict(urllib.parse.parse_qsl(parts.query))
        page = query.pop("page", None)
        query.pop("per_page", None)
        key = parts.path
        if query:
            key += "?" + urllib.parse.urlencode(sorted(query.items()))
        if key not in self.routes and parts.path in self.routes:
            key = parts.path
        if key not in self.routes:
            raise GitLabError(f"GET {parts.path} -> 404", status=404)
        body = self.routes[key]
        if callable(body):
            body = body()
        if isinstance(body, Status):
            raise GitLabError(
                f"GET {parts.path} -> {body.code}",
                status=body.code,
                retry_after=body.retry_after,
            )
        if page is None or not isinstance(body, list):
            return body, {}
        n = int(page)
        chunk = body[(n - 1) * self.page_size : n * self.page_size]
        more = n * self.page_size < len(body)
        return chunk, {"x-next-page": str(n + 1) if more else ""}
