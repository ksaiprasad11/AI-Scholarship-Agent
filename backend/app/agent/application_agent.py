"""
Application Agent — portal exploration and form filling.

Skeleton for tasks 7.3–7.4.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class ApplicationAgent:
    """Drives portal exploration, workflow learning, and form filling."""

    async def explore(self, run_id: str, portal_url: str) -> None:
        """Explore the portal and learn its workflow. Stub — task 7.3."""
        logger.info("ApplicationAgent.explore() — not yet implemented")

    async def fill(self, run_id: str) -> None:
        """Fill the application form. Stub — task 7.4."""
        logger.info("ApplicationAgent.fill() — not yet implemented")

    async def submit(self, run_id: str) -> None:
        """Execute final submission after approval. Stub — task 7.6."""
        logger.info("ApplicationAgent.submit() — not yet implemented")
