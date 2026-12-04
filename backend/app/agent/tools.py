"""
Agent tools — deterministic functions the agent can call.

KEY RULE:
  The LLM decides *which* tools to call and *interprets* results.
  The tools themselves do NOT call the LLM — they use exact rules,
  database queries, and the eligibility engine.

Each tool function is async, accepts a ToolContext, and returns a plain dict
that the planner/service layer can log as a RunStep detail.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.eligibility_engine import evaluate as engine_evaluate
from app.models.document import Document
from app.models.profile import Profile
from app.models.scholarship import Scholarship
from app.services.scholarship_service import ScholarshipService, _profile_to_dict, _scholarship_to_dict

logger = logging.getLogger(__name__)

_LIST_COLS = {
    "eligible_education_levels", "eligible_courses", "eligible_branches",
    "eligible_states", "eligible_categories", "eligible_genders", "required_documents",
}


@dataclass
class ToolContext:
    """Passed to every tool so they can access the DB session."""
    db: AsyncSession


# ── Profile tools ─────────────────────────────────────────────────────────────

async def load_profile(ctx: ToolContext, profile_id: str) -> dict[str, Any]:
    """
    Load a student profile from the database.
    Returns a serialized profile dict or raises ValueError if not found.
    """
    result = await ctx.db.execute(select(Profile).where(Profile.id == profile_id))
    profile = result.scalar_one_or_none()
    if profile is None:
        raise ValueError(f"Profile {profile_id!r} not found")

    # Decode JSON array/object columns
    profile_dict = _profile_to_dict(profile)
    for col in ("languages", "activities", "essays", "financial"):
        val = profile_dict.get(col)
        if isinstance(val, str) and val:
            try:
                profile_dict[col] = json.loads(val)
            except json.JSONDecodeError:
                pass

    return {
        "status": "ok",
        "profile": {k: v for k, v in profile_dict.items()
                    if k not in ("created_at", "updated_at") and not k.startswith("_")},
    }


async def list_profile_documents(ctx: ToolContext, profile_id: str) -> dict[str, Any]:
    """List documents uploaded for a profile."""
    result = await ctx.db.execute(
        select(Document).where(Document.profile_id == profile_id).order_by(Document.created_at)
    )
    docs = result.scalars().all()
    return {
        "status": "ok",
        "documents": [
            {
                "id": d.id,
                "name": d.name,
                "doc_type": d.doc_type,
                "file_path": d.file_path,
                "mime_type": d.mime_type,
                "size_bytes": d.size_bytes,
            }
            for d in docs
        ],
        "count": len(docs),
    }


# ── Scholarship tools ─────────────────────────────────────────────────────────

async def list_scholarships(
    ctx: ToolContext,
    education_level: str | None = None,
    category: str | None = None,
    state: str | None = None,
    search: str | None = None,
) -> dict[str, Any]:
    """
    List scholarships with optional filters.
    Returns a summary of each scholarship (not full details).
    """
    svc = ScholarshipService(ctx.db)
    scholarships = await svc.list_all(
        education_level=education_level,
        category=category,
        state=state,
        search=search,
    )
    return {
        "status": "ok",
        "scholarships": [
            {
                "id": s.id,
                "name": s.name,
                "provider": s.provider,
                "deadline": s.deadline,
                "amount": s.amount,
                "is_demo": s.is_demo,
                "min_education_level": s.min_education_level,
                "eligible_categories": json.loads(s.eligible_categories or "[]"),
                "eligible_states": json.loads(s.eligible_states or "[]"),
                "max_annual_income": s.max_annual_income,
            }
            for s in scholarships
        ],
        "count": len(scholarships),
    }


async def get_scholarship(ctx: ToolContext, scholarship_id: str) -> dict[str, Any]:
    """Load the full details of a single scholarship."""
    result = await ctx.db.execute(
        select(Scholarship).where(Scholarship.id == scholarship_id)
    )
    s = result.scalar_one_or_none()
    if s is None:
        raise ValueError(f"Scholarship {scholarship_id!r} not found")

    s_dict = _scholarship_to_dict(s)
    return {"status": "ok", "scholarship": s_dict}


# ── Eligibility tools ─────────────────────────────────────────────────────────

async def check_eligibility(
    ctx: ToolContext,
    profile_id: str,
    scholarship_id: str,
) -> dict[str, Any]:
    """
    Run the deterministic eligibility engine for one profile+scholarship pair.

    This is the authoritative eligibility decision — the LLM must not
    override or re-interpret this result.
    """
    # Load profile
    prof_result = await ctx.db.execute(select(Profile).where(Profile.id == profile_id))
    profile = prof_result.scalar_one_or_none()
    if profile is None:
        raise ValueError(f"Profile {profile_id!r} not found")

    # Load scholarship
    s_result = await ctx.db.execute(
        select(Scholarship).where(Scholarship.id == scholarship_id)
    )
    scholarship = s_result.scalar_one_or_none()
    if scholarship is None:
        raise ValueError(f"Scholarship {scholarship_id!r} not found")

    profile_dict = _profile_to_dict(profile)
    s_dict = _scholarship_to_dict(scholarship)
    result = engine_evaluate(profile_dict, s_dict)

    return {
        "status": "ok",
        "eligible": result.eligible,
        "match_score": round(result.match_score, 3),
        "matched_criteria": result.matched_criteria,
        "failed_criteria": result.failed_criteria,
        "missing_information": result.missing_information,
        "scholarship_name": scholarship.name,
        "profile_name": profile.full_name,
    }


async def check_eligibility_all(ctx: ToolContext, profile_id: str) -> dict[str, Any]:
    """
    Run the eligibility engine for ALL scholarships for a profile.
    Returns eligible ones first, sorted by match_score.
    """
    svc = ScholarshipService(ctx.db)
    pairs = await svc.check_eligibility(profile_id)

    eligible = []
    not_eligible = []
    for s, er in pairs:
        entry = {
            "scholarship_id": s.id,
            "scholarship_name": s.name,
            "provider": s.provider,
            "deadline": s.deadline,
            "amount": s.amount,
            "eligible": er.eligible,
            "match_score": round(er.match_score, 3),
            "failed_criteria_count": len(er.failed_criteria),
            "missing_count": len(er.missing_information),
            "top_fail_reason": er.failed_criteria[0]["detail"] if er.failed_criteria else None,
        }
        if er.eligible:
            eligible.append(entry)
        else:
            not_eligible.append(entry)

    return {
        "status": "ok",
        "eligible_count": len(eligible),
        "not_eligible_count": len(not_eligible),
        "eligible": eligible,
        "not_eligible": not_eligible,
    }


# ── Mock browser tools (replaced by webcmd in Phase 7) ───────────────────────

async def mock_open_portal(ctx: ToolContext, scholarship_id: str) -> dict[str, Any]:
    """
    MOCK — simulates opening a scholarship portal.
    In Phase 7 this will call BrowserService.create_session() + navigate().
    """
    result = await ctx.db.execute(
        select(Scholarship).where(Scholarship.id == scholarship_id)
    )
    s = result.scalar_one_or_none()
    portal_url = (s.application_url or s.website_url) if s else None

    return {
        "status": "mock",
        "session_id": f"mock-session-{scholarship_id[:8]}",
        "portal_url": portal_url or "https://scholarships.gov.in",
        "note": "Mock browser session — webcmd not yet integrated",
    }


async def mock_explore_workflow(ctx: ToolContext, session_id: str) -> dict[str, Any]:
    """
    MOCK — simulates exploring a portal's application workflow.
    In Phase 7 this will call BrowserService.snapshot() + LLM plan.
    """
    return {
        "status": "mock",
        "session_id": session_id,
        "discovered_steps": [
            {"step_id": "s1", "type": "navigate", "description": "Go to application page"},
            {"step_id": "s2", "type": "fill", "field_key": "full_name", "description": "Fill applicant name"},
            {"step_id": "s3", "type": "fill", "field_key": "dob", "description": "Fill date of birth"},
            {"step_id": "s4", "type": "fill", "field_key": "category", "description": "Select category"},
            {"step_id": "s5", "type": "fill", "field_key": "percentage", "description": "Fill academic score"},
            {"step_id": "s6", "type": "fill", "field_key": "annual_income", "description": "Fill family income"},
            {"step_id": "s7", "type": "upload", "field_key": "income_certificate", "description": "Upload income certificate"},
            {"step_id": "s8", "type": "verify", "description": "Verify all fields filled"},
        ],
        "note": "Mock workflow discovery — webcmd not yet integrated",
    }


async def mock_fill_form(
    ctx: ToolContext, session_id: str, profile_id: str, workflow_steps: list[dict]
) -> dict[str, Any]:
    """
    MOCK — simulates filling a scholarship application form.
    In Phase 7 this will call BrowserService.run_program() per step.
    """
    prof_result = await ctx.db.execute(select(Profile).where(Profile.id == profile_id))
    profile = prof_result.scalar_one_or_none()

    filled_fields = []
    missing_fields = []

    # Map profile fields to form steps
    field_map = {
        "full_name": getattr(profile, "full_name", None),
        "dob": getattr(profile, "dob", None),
        "category": getattr(profile, "category", None),
        "percentage": getattr(profile, "percentage", None),
        "cgpa": getattr(profile, "cgpa", None),
        "annual_income": getattr(profile, "annual_income", None),
        "state": getattr(profile, "state", None),
        "college_name": getattr(profile, "college_name", None),
        "course": getattr(profile, "course", None),
        "branch": getattr(profile, "branch", None),
        "current_year": getattr(profile, "current_year", None),
    } if profile else {}

    for step in workflow_steps:
        fk = step.get("field_key")
        if step.get("type") in ("fill", "select") and fk:
            value = field_map.get(fk)
            if value is not None:
                filled_fields.append({
                    "field_key": fk,
                    "value": str(value),
                    "step_description": step.get("description", ""),
                })
            else:
                missing_fields.append({
                    "field_key": fk,
                    "step_description": step.get("description", ""),
                })
        elif step.get("type") == "upload":
            # Check if document exists
            docs_result = await ctx.db.execute(
                select(Document).where(Document.profile_id == profile_id)
            )
            docs = docs_result.scalars().all()
            if docs:
                filled_fields.append({
                    "field_key": step.get("field_key", "document"),
                    "value": f"[{docs[0].name}]",
                    "step_description": step.get("description", ""),
                })
            else:
                missing_fields.append({
                    "field_key": step.get("field_key", "document"),
                    "step_description": step.get("description", "Upload required"),
                })

    return {
        "status": "mock",
        "session_id": session_id,
        "filled_count": len(filled_fields),
        "missing_count": len(missing_fields),
        "filled_fields": filled_fields,
        "missing_fields": missing_fields,
        "form_snapshot": {
            "title": "Application form (mock snapshot)",
            "url": "https://scholarships.gov.in/apply",
        },
        "note": "Mock form fill — webcmd not yet integrated",
    }


async def mock_validate_form(ctx: ToolContext, session_id: str, fill_result: dict) -> dict[str, Any]:
    """
    MOCK — validates the filled form.
    In Phase 7 this will snapshot the page and check validation errors.
    """
    missing = fill_result.get("missing_fields", [])
    warnings = []

    if missing:
        warnings = [f"Field '{m['field_key']}' not filled: {m['step_description']}" for m in missing]

    return {
        "status": "mock",
        "session_id": session_id,
        "valid": len(missing) == 0,
        "warnings": warnings,
        "error_count": 0,  # mock — no real form errors
        "note": "Mock validation — webcmd not yet integrated",
    }


# ── Tool registry ─────────────────────────────────────────────────────────────

TOOL_REGISTRY: dict[str, Any] = {
    "load_profile": load_profile,
    "list_profile_documents": list_profile_documents,
    "list_scholarships": list_scholarships,
    "get_scholarship": get_scholarship,
    "check_eligibility": check_eligibility,
    "check_eligibility_all": check_eligibility_all,
    "mock_open_portal": mock_open_portal,
    "mock_explore_workflow": mock_explore_workflow,
    "mock_fill_form": mock_fill_form,
    "mock_validate_form": mock_validate_form,
}
