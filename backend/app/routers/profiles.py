"""Profile CRUD endpoints."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.profile import ProfileCreate, ProfileRead, ProfileUpdate
from app.services.profile_service import ProfileNotFoundError, ProfileService

router = APIRouter(prefix="/profiles", tags=["Profiles"])


def _serialize(p) -> ProfileRead:
    """Convert an ORM Profile row to a ProfileRead schema.

    JSON-string columns are decoded back to Python objects.
    Missing columns (legacy rows) default to None gracefully.
    """
    def _j(v: str | None):
        return json.loads(v) if v else None

    return ProfileRead.model_validate(
        {
            # Identity
            "id": p.id,
            "created_at": p.created_at,
            "updated_at": p.updated_at,
            # Personal
            "full_name": p.full_name,
            "dob": p.dob,
            "gender": getattr(p, "gender", None),
            "nationality": p.nationality,
            "domicile_state": getattr(p, "domicile_state", None),
            "state": getattr(p, "state", None),
            "district": getattr(p, "district", None),
            "phone": getattr(p, "phone", None),
            "email": getattr(p, "email", None),
            # Social
            "category": getattr(p, "category", None),
            "religion": getattr(p, "religion", None),
            "is_differently_abled": getattr(p, "is_differently_abled", None),
            # Academic
            "education_level": getattr(p, "education_level", None),
            "college_name": getattr(p, "college_name", None),
            "college_type": getattr(p, "college_type", None),
            "university": getattr(p, "university", None),
            "course": getattr(p, "course", None),
            "branch": getattr(p, "branch", None),
            "current_year": getattr(p, "current_year", None),
            "total_years": getattr(p, "total_years", None),
            "percentage": getattr(p, "percentage", None),
            "cgpa": getattr(p, "cgpa", None),
            "gpa": p.gpa,
            "twelfth_percentage": getattr(p, "twelfth_percentage", None),
            "tenth_percentage": getattr(p, "tenth_percentage", None),
            "field": p.field,
            "degree": p.degree,
            # Financial
            "annual_income": getattr(p, "annual_income", None),
            # JSON fields
            "languages": _j(p.languages),
            "activities": _j(p.activities),
            "essays": _j(p.essays),
            "financial": _j(p.financial),
        }
    )


@router.post("", response_model=ProfileRead, status_code=status.HTTP_201_CREATED)
async def create_profile(body: ProfileCreate, db: AsyncSession = Depends(get_db)):
    svc = ProfileService(db)
    profile = await svc.create(body)
    return _serialize(profile)


@router.get("", response_model=list[ProfileRead])
async def list_profiles(db: AsyncSession = Depends(get_db)):
    svc = ProfileService(db)
    profiles = await svc.list_all()
    return [_serialize(p) for p in profiles]


@router.get("/{profile_id}", response_model=ProfileRead)
async def get_profile(profile_id: str, db: AsyncSession = Depends(get_db)):
    svc = ProfileService(db)
    try:
        profile = await svc.get(profile_id)
    except ProfileNotFoundError:
        raise HTTPException(status_code=404, detail="Profile not found")
    return _serialize(profile)


@router.put("/{profile_id}", response_model=ProfileRead)
async def update_profile(
    profile_id: str, body: ProfileUpdate, db: AsyncSession = Depends(get_db)
):
    svc = ProfileService(db)
    try:
        profile = await svc.update(profile_id, body)
    except ProfileNotFoundError:
        raise HTTPException(status_code=404, detail="Profile not found")
    return _serialize(profile)


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_profile(profile_id: str, db: AsyncSession = Depends(get_db)):
    svc = ProfileService(db)
    try:
        await svc.delete(profile_id)
    except ProfileNotFoundError:
        raise HTTPException(status_code=404, detail="Profile not found")
