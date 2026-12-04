"""
BrowserService protocol / interface.

The agent layer ONLY imports from this module.  It never calls webcmd
(or any other browser backend) directly.  Swap the adapter in
get_browser_service() without touching any agent code.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any


@dataclass
class SnapshotResult:
    """Structured representation of a page snapshot."""
    url: str = ""
    title: str = ""
    # The act-mode snapshot — a structured list of interactive elements.
    elements: list[dict[str, Any]] = field(default_factory=list)
    # Raw text extracted in read mode.
    text: str = ""
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class RunResult:
    """Result from executing a browser program."""
    success: bool = False
    return_value: Any = None
    snapshot_diff: dict[str, Any] = field(default_factory=dict)
    logs: list[str] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class FetchResult:
    """Result from a direct URL fetch (no browser)."""
    url: str = ""
    content: str = ""
    # webcmd returns FETCH_REQUIRES_BROWSER when the page needs JS rendering.
    requires_browser: bool = False
    raw: dict[str, Any] = field(default_factory=dict)


class BrowserService:
    """
    Abstract browser service interface.

    All methods are async and raise BrowserServiceError on failure.
    Concrete implementations live in adapter modules (e.g. webcmd_adapter.py).
    """

    async def create_session(self, profile: str, label: str) -> str:
        """Create a named browser session and return its immutable session ID."""
        raise NotImplementedError

    async def close_session(self, session_id: str) -> None:
        """Close and release a browser session."""
        raise NotImplementedError

    async def navigate(self, session_id: str, url: str) -> SnapshotResult:
        """Navigate the session to a URL and return the resulting snapshot."""
        raise NotImplementedError

    async def snapshot(
        self, session_id: str, mode: str = "act"
    ) -> SnapshotResult:
        """
        Capture the current page state.

        mode: "act" (interactive elements), "tree" (full DOM), "read" (text)
        """
        raise NotImplementedError

    async def run_program(
        self, session_id: str, js: str, timeout: int = 45
    ) -> RunResult:
        """
        Execute a Playwright-style JS snippet inside the session sandbox.

        The program has access to `page`, `context`, `browser`, and `console`
        globals.  It cannot access Node.js, the filesystem, or env vars.
        """
        raise NotImplementedError

    async def fetch_url(self, url: str) -> FetchResult:
        """
        Fetch a public URL without opening a browser session.

        Returns FetchResult.requires_browser=True if the page needs JS rendering.
        """
        raise NotImplementedError


class BrowserServiceError(Exception):
    """Raised when a browser operation fails."""

    def __init__(self, message: str, exit_code: int = -1, stderr: str = "") -> None:
        super().__init__(message)
        self.exit_code = exit_code
        self.stderr = stderr


@lru_cache(maxsize=1)
def get_browser_service() -> BrowserService:
    """
    Factory that returns the configured browser service implementation.

    Currently always returns WebcmdAdapter.  Swap here when integrating
    a different backend.
    """
    from app.browser.webcmd_adapter import WebcmdAdapter
    from app.config import get_settings

    settings = get_settings()
    return WebcmdAdapter(
        cli_path=settings.webcmd_cli_path,
        default_profile=settings.webcmd_profile,
    )
