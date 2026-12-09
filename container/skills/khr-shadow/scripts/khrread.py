"""Loads khr-intake's read-only GitLab client by file path, so nothing else of intake's is importable here."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_PATH = (
    Path(__file__).resolve().parents[2] / "khr-intake" / "scripts" / "gitlab_read.py"
)


def _load():
    existing = sys.modules.get("gitlab_read")
    if existing is not None and Path(existing.__file__ or "").resolve() == _PATH:
        return existing
    spec = importlib.util.spec_from_file_location("gitlab_read", _PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules["gitlab_read"] = module
    spec.loader.exec_module(module)
    return module


_gl = _load()
BudgetExceeded = _gl.BudgetExceeded
GitLabError = _gl.GitLabError
ReadOnlyError = _gl.ReadOnlyError
ReadOnlyGitLab = _gl.ReadOnlyGitLab
urllib_transport = _gl.urllib_transport
GatewayError = _gl.GatewayError
require_gateway = _gl.require_gateway
