"""CRUD operations for student profiles."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.profile import Profile
from app.schemas.profile import ProfileCreate, ProfileUpdate

# Fields stored as JSON text in the DB
_JSON_FIELDS = {"languages", "activities", "essays", "financial"}

# All simple scalar fields that map 1-to-1 from schema → model column
_SCALAR_FIELDS = {
    "full_name", "dob", "gender", "nationality", "domicile_state",
    "state", "district", "phone", "email",
    "category", "religion", "is_differently_abled",
    "education_level", "college_name", "college_type", "university",
    "course", "branch", "current_year", "total_years",
    "percentage", "cgpa", "gpa", "twelfth_percentage", "tenth_percentage",
    "field", "degree",
    "annual_income",
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


class ProfileNotFoundError(Exception):
    pass


def _encode(field: str, value: object) -> object:
    """Encode a value for storage: JSON-encode list/dict fields."""
    if field in _JSON_FIELDS and value is not None:
        return json.dumps(value)
    return value


def _build_model_kwargs(data: ProfileCreate | ProfileUpdate, *, exclude_unset: bool = False) -> dict:
    """Convert a schema instance to a dict of model column values."""
    raw = data.model_dump(exclude_unset=exclude_unset)
    kwargs: dict = {}
    for field, value in raw.items():
        kwargs[field] = _encode(field, value)
    return kwargs


class ProfileService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def create(self, data: ProfileCreate) -> Profile:
        kwargs = _build_model_kwargs(data)
        profile = Profile(id=str(uuid.uuid4()), **kwargs)
        self._db.add(profile)
        await self._db.flush()
        return profile

    async def get(self, profile_id: str) -> Profile:
        result = await self._db.execute(
            select(Profile).where(Profile.id == profile_id)
        )
        profile = result.scalar_one_or_none()
        if profile is None:
            raise ProfileNotFoundError(f"Profile {profile_id!r} not found")
        return profile

    async def update(self, profile_id: str, data: ProfileUpdate) -> Profile:
        profile = await self.get(profile_id)
        # Only apply fields that were explicitly provided in the request
        kwargs = _build_model_kwargs(data, exclude_unset=True)
        for field, value in kwargs.items():
            setattr(profile, field, value)
        profile.updated_at = _now()
        await self._db.flush()
        return profile

    async def delete(self, profile_id: str) -> None:
        profile = await self.get(profile_id)
        await self._db.delete(profile)
        await self._db.flush()

    async def list_all(self) -> list[Profile]:
        result = await self._db.execute(
            select(Profile).order_by(Profile.created_at.desc())
        )
        return list(result.scalars().all())
