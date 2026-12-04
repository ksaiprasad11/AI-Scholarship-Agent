"""Scholarship listing, detail, and eligibility endpoints."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.scholarship import (
    EligibilityCriterion,
    EligibilityResult,
    MissingField,
    ScholarshipRead,
)
from app.services.scholarship_service import (
    ProfileNotFoundError,
    ScholarshipNotFoundError,
    ScholarshipService,
)

router = APIRouter(prefix="/scholarships", tags=["Scholarships"])

# ── Serializer ────────────────────────────────────────────────────────────────

def _parse_list(value: str | None) -> list[str]:
    if not value:
        return []
    try:
        result = json.loads(value)
        return result if isinstance(result, list) else []
    except (json.JSONDecodeError, TypeError):
        return []


def _serialize(s) -> ScholarshipRead:
    return ScholarshipRead(
        id=s.id,
        created_at=s.created_at,
        name=s.name,
        provider=s.provider,
        description=s.description,
        website_url=s.website_url,
        application_url=s.application_url,
        source_url=s.source_url,
        amount=s.amount,
        amount_value=s.amount_value,
        currency=s.currency,
        deadline=s.deadline,
        is_recurring=s.is_recurring,
        min_education_level=s.min_education_level,
        eligible_education_levels=_parse_list(s.eligible_education_levels),
        eligible_courses=_parse_list(s.eligible_courses),
        eligible_branches=_parse_list(s.eligible_branches),
        min_percentage=s.min_percentage,
        min_cgpa=s.min_cgpa,
        min_twelfth_percentage=s.min_twelfth_percentage,
        min_tenth_percentage=s.min_tenth_percentage,
        eligible_states=_parse_list(s.eligible_states),
        eligible_categories=_parse_list(s.eligible_categories),
        eligible_genders=_parse_list(s.eligible_genders),
        eligible_nationality=s.eligible_nationality,
        for_differently_abled=s.for_differently_abled,
        max_annual_income=s.max_annual_income,
        min_annual_income=s.min_annual_income,
        required_documents=_parse_list(s.required_documents),
        additional_rules=s.additional_rules,
        is_demo=s.is_demo,
    )


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("", response_model=list[ScholarshipRead])
async def list_scholarships(
    education_level: str | None = Query(None),
    category: str | None = Query(None),
    state: str | None = Query(None),
    search: str | None = Query(None),
    include_demo: bool = Query(True),
    db: AsyncSession = Depends(get_db),
):
    """List scholarships with optional filters."""
    svc = ScholarshipService(db)
    scholarships = await svc.list_all(
        education_level=education_level,
        category=category,
        state=state,
        search=search,
        include_demo=include_demo,
    )
    return [_serialize(s) for s in scholarships]


@router.get("/eligible/{profile_id}", response_model=list[EligibilityResult])
async def get_eligible_scholarships(
    profile_id: str,
    db: AsyncSession = Depends(get_db),
):
    """
    Run the deterministic eligibility engine for the given student profile.

    Returns all scholarships with:
      - eligible: bool
      - match_score: 0.0–1.0
      - matched_criteria: which rules passed
      - failed_criteria: which rules failed
      - missing_information: profile fields needed but absent

    Results are sorted: eligible first, then by match_score descending.
    """
    svc = ScholarshipService(db)
    try:
        pairs = await svc.check_eligibility(profile_id)
    except ProfileNotFoundError:
        raise HTTPException(status_code=404, detail="Profile not found")

    out: list[EligibilityResult] = []
    for scholarship, result in pairs:
        out.append(
            EligibilityResult(
                scholarship=_serialize(scholarship),
                eligible=result.eligible,
                match_score=result.match_score,
                matched_criteria=[
                    EligibilityCriterion(**c) for c in result.matched_criteria
                ],
                failed_criteria=[
                    EligibilityCriterion(**c) for c in result.failed_criteria
                ],
                missing_information=[
                    MissingField(**m) for m in result.missing_information
                ],
            )
        )
    return out


@router.get("/{scholarship_id}", response_model=ScholarshipRead)
async def get_scholarship(
    scholarship_id: str, db: AsyncSession = Depends(get_db)
):
    """Get a single scholarship by ID."""
    svc = ScholarshipService(db)
    try:
        s = await svc.get(scholarship_id)
    except ScholarshipNotFoundError:
        raise HTTPException(status_code=404, detail="Scholarship not found")
    return _serialize(s)


# ── Legacy endpoint — kept for backward compatibility ────────────────────────

@router.post("/match", include_in_schema=False)
async def match_scholarships_legacy(
    body: dict,
    db: AsyncSession = Depends(get_db),
):
    """
    Legacy match endpoint. Redirects to the eligibility engine.
    Returns the old MatchResult shape so existing frontend code still works.
    """
    profile_id = body.get("profile_id", "")
    svc = ScholarshipService(db)
    try:
        pairs = await svc.check_eligibility(profile_id)
    except ProfileNotFoundError:
        raise HTTPException(status_code=404, detail="Profile not found")

    results = []
    for s, er in pairs:
        # Build a human-readable explanation from the engine output
        if er.eligible:
            parts = [f"Eligible. {len(er.matched_criteria)} criteria met."]
            if er.missing_information:
                parts.append(f"{len(er.missing_information)} fields missing from your profile.")
        else:
            reasons = "; ".join(c["detail"] for c in er.failed_criteria[:2])
            parts = [f"Not eligible: {reasons}"]

        results.append({
            "scholarship": _serialize(s).model_dump(),
            "score": er.match_score,
            "explanation": " ".join(parts),
        })
    return results
