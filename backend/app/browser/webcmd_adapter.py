"""
webcmd CLI adapter.

This is the ONLY file in the codebase that knows about the webcmd CLI
command surface.  All other code uses the BrowserService interface.

CLI surface used (from webcmd official docs):
  webcmd --profile <p> session create <label> -f json
  webcmd --profile <p> session close <id>
  webcmd --profile <p> --session <id> browser tabs
  webcmd --profile <p> --session <id> browser snapshot --snapshot-mode <mode> -f json
  webcmd --profile <p> --session <id> browser run --stdin --timeout <t>
  webcmd web fetch --url <url>
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from app.browser.service import (
    BrowserService,
    BrowserServiceError,
    FetchResult,
    RunResult,
    SnapshotResult,
)

logger = logging.getLogger(__name__)

_FETCH_REQUIRES_BROWSER = "FETCH_REQUIRES_BROWSER"
_FETCH_BLOCKED = "FETCH_BLOCKED"


class WebcmdAdapter(BrowserService):
    """
    Implements BrowserService by invoking the webcmd CLI as a subprocess.

    Every CLI call passes -f json and we parse stdout as JSON.
    Errors are surfaced as BrowserServiceError with the exit code and stderr.
    """

    def __init__(self, cli_path: str = "webcmd", default_profile: str = "default") -> None:
        self._cli = cli_path
        self._profile = default_profile

    # ── Internal helpers ──────────────────────────────────────────────────────

    async def _run_cli(
        self,
        args: list[str],
        stdin_data: str | None = None,
        timeout: int = 60,
    ) -> dict[str, Any]:
        """
        Run the webcmd CLI with the given arguments.

        Returns parsed JSON output.
        Raises BrowserServiceError on non-zero exit or JSON parse failure.
        """
        cmd = [self._cli, *args]
        logger.debug("webcmd: %s", " ".join(cmd))

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdin=asyncio.subprocess.PIPE if stdin_data is not None else asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        try:
            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                proc.communicate(stdin_data.encode() if stdin_data else None),
                timeout=timeout,
            )
        except asyncio.TimeoutError as exc:
            proc.kill()
            raise BrowserServiceError(
                f"webcmd timed out after {timeout}s: {' '.join(cmd)}"
            ) from exc

        stdout = stdout_bytes.decode(errors="replace")
        stderr = stderr_bytes.decode(errors="replace")
        exit_code = proc.returncode or 0

        logger.debug("webcmd exit=%d stdout=%r stderr=%r", exit_code, stdout[:200], stderr[:200])

        if exit_code != 0:
            raise BrowserServiceError(
                f"webcmd exited with code {exit_code}: {stderr.strip()}",
                exit_code=exit_code,
                stderr=stderr,
            )

        if not stdout.strip():
            return {}

        try:
            return json.loads(stdout)
        except json.JSONDecodeError as exc:
            raise BrowserServiceError(
                f"webcmd returned non-JSON output: {stdout[:300]}"
            ) from exc

    # ── BrowserService implementation ─────────────────────────────────────────

    async def create_session(self, profile: str, label: str) -> str:
        """
        webcmd --profile <p> session create <label> -f json
        Returns the immutable session ID.
        """
        data = await self._run_cli(
            ["--profile", profile, "session", "create", label, "-f", "json"]
        )
        session_id: str = data.get("id") or data.get("session_id") or ""
        if not session_id:
            raise BrowserServiceError(
                f"webcmd session create returned no ID: {data}"
            )
        logger.info("Created webcmd session %r for profile %r", session_id, profile)
        return session_id

    async def close_session(self, session_id: str) -> None:
        """
        webcmd --profile <p> session close <id>
        """
        try:
            await self._run_cli(
                ["--profile", self._profile, "session", "close", session_id]
            )
        except BrowserServiceError as exc:
            # Log but don't re-raise — session cleanup should not crash the caller.
            logger.warning("Failed to close session %r: %s", session_id, exc)

    async def navigate(self, session_id: str, url: str) -> SnapshotResult:
        """
        Navigate using a browser run program, then capture a snapshot.
        """
        js = f"await page.goto({json.dumps(url)}, {{waitUntil: 'networkidle'}});"
        await self.run_program(session_id, js)
        return await self.snapshot(session_id, mode="act")

    async def snapshot(self, session_id: str, mode: str = "act") -> SnapshotResult:
        """
        webcmd --profile <p> --session <id> browser snapshot --snapshot-mode <mode> -f json
        """
        data = await self._run_cli(
            [
                "--profile", self._profile,
                "--session", session_id,
                "browser", "snapshot",
                "--snapshot-mode", mode,
                "-f", "json",
            ]
        )
        return SnapshotResult(
            url=data.get("url", ""),
            title=data.get("title", ""),
            elements=data.get("elements", []),
            text=data.get("text", ""),
            raw=data,
        )

    async def run_program(
        self, session_id: str, js: str, timeout: int = 45
    ) -> RunResult:
        """
        webcmd --profile <p> --session <id> browser run --stdin --timeout <t>

        Sends the JS program via stdin.
        """
        data = await self._run_cli(
            [
                "--profile", self._profile,
                "--session", session_id,
                "browser", "run",
                "--stdin",
                "--timeout", str(timeout),
                "-f", "json",
            ],
            stdin_data=js,
            timeout=timeout + 10,
        )
        return RunResult(
            success=data.get("success", True),
            return_value=data.get("returnValue"),
            snapshot_diff=data.get("snapshotDiff", {}),
            logs=data.get("logs", []),
            raw=data,
        )

    async def fetch_url(self, url: str) -> FetchResult:
        """
        webcmd web fetch --url <url>
        """
        data = await self._run_cli(["web", "fetch", "--url", url])
        content = data.get("content", "")
        requires_browser = (
            content in (_FETCH_REQUIRES_BROWSER, _FETCH_BLOCKED)
            or data.get("requiresBrowser", False)
        )
        return FetchResult(
            url=url,
            content="" if requires_browser else content,
            requires_browser=requires_browser,
            raw=data,
        )
