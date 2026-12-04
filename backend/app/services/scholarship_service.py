"""Scholarship catalog and eligibility service."""

from __future__ import annotations

import json
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.eligibility_engine import EligibilityResult
from app.agent.eligibility_engine import evaluate as engine_evaluate
from app.models.profile import Profile
from app.models.scholarship import Scholarship

logger = logging.getLogger(__name__)


class ScholarshipNotFoundError(Exception):
    pass


class ProfileNotFoundError(Exception):
    pass


# ── JSON-list columns on the Scholarship model ────────────────────────────────

_LIST_COLS = {
    "eligible_education_levels",
    "eligible_courses",
    "eligible_branches",
    "eligible_states",
    "eligible_categories",
    "eligible_genders",
    "required_documents",
}


def _scholarship_to_dict(s: Scholarship) -> dict:
    """Serialize an ORM Scholarship to a plain dict the engine can consume."""
    from datetime import datetime, date
    d: dict = {}
    for col in s.__table__.columns:
        val = getattr(s, col.key, None)
        if col.key in _LIST_COLS:
            # Decode JSON list; fall back to empty list
            if val:
                try:
                    d[col.key] = json.loads(val)
                except (json.JSONDecodeError, TypeError):
                    d[col.key] = []
            else:
                d[col.key] = []
        elif isinstance(val, (datetime, date)):
            d[col.key] = val.isoformat()
        else:
            d[col.key] = val
    return d


def _profile_to_dict(p: Profile) -> dict:
    """Serialize an ORM Profile to a plain dict the engine can consume."""
    from datetime import datetime, date
    d: dict = {}
    for col in p.__table__.columns:
        val = getattr(p, col.key, None)
        if isinstance(val, (datetime, date)):
            d[col.key] = val.isoformat()
        else:
            d[col.key] = val
    return d


class ScholarshipService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    # ── Queries ───────────────────────────────────────────────────────────────

    async def list_all(
        self,
        education_level: str | None = None,
        category: str | None = None,
        state: str | None = None,
        search: str | None = None,
        include_demo: bool = True,
    ) -> list[Scholarship]:
        stmt = select(Scholarship).order_by(Scholarship.deadline.asc().nullslast())

        results = list((await self._db.execute(stmt)).scalars().all())

        # In-process filtering (small dataset in MVP)
        filtered = []
        for s in results:
            if not include_demo and s.is_demo:
                continue
            if search:
                haystack = f"{s.name} {s.provider or ''}".lower()
                if search.lower() not in haystack:
                    continue
            if education_level:
                levels = json.loads(s.eligible_education_levels or "[]")
                if levels and education_level not in levels:
                    continue
            if category:
                cats = json.loads(s.eligible_categories or "[]")
                if cats and category not in cats:
                    continue
            if state:
                states = json.loads(s.eligible_states or "[]")
                if states and state not in states:
                    continue
            filtered.append(s)

        return filtered

    async def get(self, scholarship_id: str) -> Scholarship:
        result = await self._db.execute(
            select(Scholarship).where(Scholarship.id == scholarship_id)
        )
        scholarship = result.scalar_one_or_none()
        if scholarship is None:
            raise ScholarshipNotFoundError(f"Scholarship {scholarship_id!r} not found")
        return scholarship

    # ── Eligibility ───────────────────────────────────────────────────────────

    async def check_eligibility(
        self, profile_id: str
    ) -> list[tuple[Scholarship, EligibilityResult]]:
        """
        Run the deterministic eligibility engine for every scholarship
        against the given student profile.

        Returns a list of (Scholarship, EligibilityResult) sorted by:
          1. Eligible first
          2. Higher match_score first
        """
        # Load profile
        from sqlalchemy import select as sa_select
        prof_result = await self._db.execute(
            sa_select(Profile).where(Profile.id == profile_id)
        )
        profile = prof_result.scalar_one_or_none()
        if profile is None:
            raise ProfileNotFoundError(f"Profile {profile_id!r} not found")

        profile_dict = _profile_to_dict(profile)

        # Load all scholarships
        scholarships = await self.list_all()

        results: list[tuple[Scholarship, EligibilityResult]] = []
        for s in scholarships:
            s_dict = _scholarship_to_dict(s)
            result = engine_evaluate(profile_dict, s_dict)
            results.append((s, result))

        # Sort: eligible first, then by score descending
        results.sort(key=lambda x: (not x[1].eligible, -x[1].match_score))
        return results
