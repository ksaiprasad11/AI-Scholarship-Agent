"""
Discovery Agent — scholarship matching.

Skeleton for task 5.1.  Full implementation will:
  1. Hard-filter scholarships by hard eligibility criteria (no LLM needed).
  2. Call the LLM to rank and explain remaining matches.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class DiscoveryAgent:
    """Matches a student profile against scholarships and explains eligibility."""

    def __init__(self) -> None:
        # LLM provider injected at runtime (task 5.1)
        pass

    async def match(self, profile_id: str) -> list[dict]:
        """
        Return a ranked list of matching scholarships with explanations.
        Stub — returns empty list until task 5.1 is implemented.
        """
        logger.info("DiscoveryAgent.match() called for profile_id=%s — not yet implemented", profile_id)
        return []
