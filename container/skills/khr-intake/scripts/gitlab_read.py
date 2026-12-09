"""A GitLab REST client that can only read.

There is no write method. Every request is a GET to ``/api/v4/...`` on the
configured host. Redirects are refused and no credential is ever sent: the
credential gateway injects the token at the network boundary. Point
``HTTPS_PROXY`` at the gateway and ``SSL_CERT_FILE`` at its CA certificate.

Each client has a request budget. A request past the budget raises
``BudgetExceeded`` before anything is sent. Errors carry the HTTP status and
any ``Retry-After`` value, never the response body.

``require_gateway`` is the startup guard every caller that reads GitLab for
real runs first (intake ``poll``, khr-shadow ``collect`` and ``run``, the
khr-ops supervisor): without ``HTTPS_PROXY`` a read would go straight to
GitLab, around the gateway. A config sets ``"directGitLab": true`` to skip it;
only tests do, with a fake transport.
"""

from __future__ import annotations

import json
import os
import stat
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterator, Mapping
from typing import Any

Transport = Callable[[str], tuple[Any, dict[str, str]]]


class ReadOnlyError(RuntimeError):
    """Raised for anything other than a plain read of the configured host."""


class GitLabError(RuntimeError):
    """A failed read. ``status`` and ``retry_after`` are set when known."""

    def __init__(
        self, message: str, status: int | None = None, retry_after: int | None = None
    ):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


class BudgetExceeded(GitLabError):
    """The request budget for this pass is used up."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        raise ReadOnlyError("redirects are refused")


def _retry_after(value: str | None) -> int | None:
    value = (value or "").strip()
    return int(value) if value.isdigit() else None


def urllib_transport(timeout: float = 60.0) -> Transport:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler(), _NoRedirect())

    def fetch(url: str) -> tuple[Any, dict[str, str]]:
        path = urllib.parse.urlsplit(url).path
        request = urllib.request.Request(
            url, method="GET", headers={"Accept": "application/json"}
        )
        try:
            with opener.open(request, timeout=timeout) as response:
                headers = {k.lower(): v for k, v in response.headers.items()}
                return json.loads(response.read().decode("utf-8")), headers
        except urllib.error.HTTPError as exc:
            retry = _retry_after(
                exc.headers.get("Retry-After") if exc.headers else None
            )
            exc.close()
            raise GitLabError(
                f"GET {path} -> {exc.code}", status=exc.code, retry_after=retry
            ) from None
        except urllib.error.URLError as exc:
            raise GitLabError(f"GET {path} unreachable: {exc.reason}") from None
        except (TimeoutError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise GitLabError(f"GET {path} failed: {type(exc).__name__}") from None

    return fetch


# --- the gateway guard ------------------------------------------------------------

GATEWAY_HINT = (
    "Load the khr gateway environment first: HTTPS_PROXY at the khr gateway's "
    "proxy URL and SSL_CERT_FILE at its CA (khr-intake's SKILL.md), or run it "
    "in khr-ops"
)


class GatewayError(ReadOnlyError):
    """The environment would send GitLab reads around the credential gateway."""


def proxy_problem(
    url: str | None, name: str, expect: tuple[str, int] | None = None
) -> str | None:
    """Why ``url`` is not a usable proxy URL, or None. Never quotes the URL:
    it carries the gateway credential. ``expect`` is the gateway's (host, port)."""
    if not url:
        return f"{name} is not set"
    try:
        parts = urllib.parse.urlsplit(url)
        port = parts.port
    except ValueError:
        return f"{name} is not a proxy URL"
    if parts.scheme not in ("http", "https") or not parts.hostname or port is None:
        return f"{name} is not a proxy URL with a host and a port"
    if expect is not None:
        host, want = expect
        if (parts.hostname.lower(), port) != (host.lower(), want):
            return (
                f"{name} points at {parts.hostname}:{port}, "
                f"not the khr gateway at {host}:{want}"
            )
    return None


def gateway_problems(
    environ: Mapping[str, str],
    gitlab_url: str,
    expect: tuple[str, int] | None = None,
) -> list[str]:
    """Everything in ``environ`` that would let a read of ``gitlab_url`` miss
    the gateway, or fail its TLS. Empty when the environment is right."""
    problems = []
    upper = environ.get("HTTPS_PROXY", "")
    lower = environ.get("https_proxy", "")
    if "HTTPS_PROXY" in environ and "https_proxy" in environ and upper != lower:
        problems.append("HTTPS_PROXY and https_proxy differ")
    # urllib prefers the lower-case name, and an empty one turns the proxy off.
    effective = lower if "https_proxy" in environ else upper
    problem = proxy_problem(effective, "HTTPS_PROXY", expect)
    if problem:
        problems.append(problem)
    # The authority urllib matches NO_PROXY against: the host and any port.
    host = urllib.parse.urlsplit(gitlab_url).netloc.lower()
    for name in ("no_proxy", "NO_PROXY"):
        value = environ.get(name, "")
        if (
            value
            and host
            and urllib.request.proxy_bypass_environment(host, {"no": value})
        ):
            problems.append(f"{name} sends {host} around the proxy")
    cert = environ.get("SSL_CERT_FILE", "")
    if not cert:
        problems.append("SSL_CERT_FILE is not set")
    else:
        try:
            st = os.stat(cert)
        except OSError:
            problems.append("SSL_CERT_FILE does not exist")
        else:
            if not stat.S_ISREG(st.st_mode) or st.st_size == 0:
                problems.append("SSL_CERT_FILE is not a non-empty file")
    return problems


def require_gateway(
    environ: Mapping[str, str],
    gitlab_url: str,
    *,
    direct: bool = False,
    expect: tuple[str, int] | None = None,
) -> None:
    """Raise ``GatewayError`` unless GitLab reads will go through the gateway.

    ``direct`` is the config's ``directGitLab``: tests only.
    """
    if direct is True:
        return
    problems = gateway_problems(environ, gitlab_url, expect)
    if problems:
        raise GatewayError(
            "refusing to read GitLab around the credential gateway: "
            + "; ".join(problems)
            + ". "
            + GATEWAY_HINT
        )


class ReadOnlyGitLab:
    def __init__(
        self,
        base_url: str,
        transport: Transport | None = None,
        timeout: float = 60.0,
        max_pages: int = 10,
    ):
        parsed = urllib.parse.urlsplit(base_url)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.username
        ):
            raise ReadOnlyError("base_url must be https://<host> with no path")
        self.base = f"https://{parsed.netloc}"
        self.host = parsed.netloc
        self.max_pages = max_pages
        self.remaining: int | None = None
        self.requests = 0
        self._fetch = transport or urllib_transport(timeout)

    def set_budget(self, limit: int | None) -> None:
        """Allow at most ``limit`` more requests (None: no limit)."""
        self.remaining = limit

    def _url(self, path: str, params: dict[str, Any] | None) -> str:
        if not path.startswith("/api/v4/") or ".." in path or "?" in path:
            raise ReadOnlyError("refusing a path outside /api/v4")
        query = urllib.parse.urlencode(
            {k: v for k, v in (params or {}).items() if v is not None}
        )
        url = f"{self.base}{path}" + (f"?{query}" if query else "")
        if urllib.parse.urlsplit(url).netloc != self.host:
            raise ReadOnlyError("refusing a different host")
        return url

    def _get(self, path: str, params: dict[str, Any] | None) -> tuple[Any, dict]:
        url = self._url(path, params)
        if self.remaining is not None:
            if self.remaining <= 0:
                raise BudgetExceeded("request budget used up")
            self.remaining -= 1
        self.requests += 1
        return self._fetch(url)

    def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        body, _ = self._get(path, params)
        return body

    def page(
        self, path: str, params: dict[str, Any] | None, page: int
    ) -> tuple[list[Any], int]:
        """Return one page and the next page number (0 when it is the last)."""
        body, headers = self._get(
            path, {**(params or {}), "per_page": 100, "page": page}
        )
        if not isinstance(body, list):
            raise GitLabError(f"expected a list from {path}")
        raw = str(headers.get("x-next-page", "")).strip()
        if not raw:
            return body, 0
        if raw != str(page + 1):
            raise GitLabError(f"non-sequential pagination from {path}")
        return body, page + 1

    def paged(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        max_pages: int | None = None,
    ) -> Iterator[Any]:
        """Yield every item across pages, strictly in order, up to a page cap."""
        page = 1
        for _ in range(max_pages or self.max_pages):
            items, page = self.page(path, params, page)
            yield from items
            if not page:
                return
        raise GitLabError(f"more than {max_pages or self.max_pages} pages from {path}")
