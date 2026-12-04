"""
Demo mode endpoints — used during the hackathon demonstration.

These endpoints drive the live demo scenario:
  1. Create a pre-filled profile and scholarship.
  2. Switch the demo portal between Version 1 and Version 2.
  3. Trigger the agent run with intentional failure + recovery.
  4. Return demo state for the frontend.

All demo data is clearly labelled. No real scholarship portals are used.
"""

from __future__ import annotations

import json
import uuid
import logging
from datetime import datetime, timezone

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.agent_run import AgentRun
from app.models.profile import Profile
from app.models.scholarship import Scholarship
from app.models.workflow_memory import WorkflowMemory
from app.config import get_settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/demo", tags=["Demo"])

DEMO_PORTAL_URL = "http://localhost:3001"


# ── Request / response schemas ─────────────────────────────────────────────────

class SwitchVersionRequest(BaseModel):
    version: int  # 1 or 2


class DemoStateResponse(BaseModel):
    portal_version: int
    portal_url: str
    portal_status: str
    demo_profile_id: str | None
    demo_scholarship_id: str | None
    active_run_id: str | None
    workflow_version: int | None
    last_recovery: str | None


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _get_or_create_demo_profile(db: AsyncSession) -> Profile:
    """Return the demo profile, creating it if it doesn't exist."""
    result = await db.execute(
        select(Profile).where(Profile.full_name == "[DEMO] Priya Sharma")
    )
    profile = result.scalar_one_or_none()
    if profile:
        return profile

    profile = Profile(
        id=str(uuid.uuid4()),
        full_name="[DEMO] Priya Sharma",
        dob="2002-07-15",
        gender="female",
        state="Maharashtra",
        district="Pune",
        domicile_state="Maharashtra",
        category="obc",
        education_level="ug",
        college_name="College of Engineering Pune",
        college_type="government",
        university="SPPU",
        course="B.Tech",
        branch="Computer Science",
        current_year=2,
        total_years=4,
        percentage=84.5,
        cgpa=8.4,
        twelfth_percentage=91.0,
        tenth_percentage=95.0,
        annual_income=280000,
        nationality="Indian",
        email="priya.demo@example.com",
        phone="9876543210",
    )
    db.add(profile)
    await db.commit()
    return profile


async def _get_demo_scholarship(db: AsyncSession) -> Scholarship | None:
    result = await db.execute(
        select(Scholarship).where(Scholarship.name.like("%TechFuture%"))
    )
    return result.scalar_one_or_none()


async def _portal_version() -> int:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.get(f"{DEMO_PORTAL_URL}/version")
            return r.json().get("version", 1)
    except Exception:
        return -1  # portal not running


async def _portal_status() -> str:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.get(f"{DEMO_PORTAL_URL}/status")
            if r.status_code == 200:
                return "online"
    except Exception:
        pass
    return "offline"


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/state", response_model=DemoStateResponse)
async def get_demo_state(db: AsyncSession = Depends(get_db)):
    """Return the current state of the hackathon demo."""
    db.expire_all()

    profile = await _get_or_create_demo_profile(db)
    scholarship = await _get_demo_scholarship(db)

    # Latest run
    run_result = await db.execute(
        select(AgentRun)
        .where(AgentRun.profile_id == profile.id)
        .order_by(AgentRun.started_at.desc())
        .limit(1)
    )
    run = run_result.scalar_one_or_none()

    # Latest workflow
    wf_result = await db.execute(
        select(WorkflowMemory)
        .where(WorkflowMemory.is_active == True)  # noqa: E712
        .order_by(WorkflowMemory.updated_at.desc())
        .limit(1)
    )
    wf = wf_result.scalar_one_or_none()

    last_recovery = None
    if wf and wf.recovery_events:
        events = json.loads(wf.recovery_events)
        if events:
            last_recovery = events[-1].get("notes", "Recovery event recorded")

    return DemoStateResponse(
        portal_version=await _portal_version(),
        portal_url=DEMO_PORTAL_URL,
        portal_status=await _portal_status(),
        demo_profile_id=profile.id,
        demo_scholarship_id=scholarship.id if scholarship else None,
        active_run_id=run.id if run else None,
        workflow_version=wf.version if wf else None,
        last_recovery=last_recovery,
    )


@router.post("/setup")
async def setup_demo(db: AsyncSession = Depends(get_db)):
    """Ensure the demo profile exists and return IDs for the frontend."""
    profile = await _get_or_create_demo_profile(db)
    scholarship = await _get_demo_scholarship(db)

    return {
        "status": "ready",
        "profile_id": profile.id,
        "scholarship_id": scholarship.id if scholarship else None,
        "message": "Demo profile ready. Start with GET /demo/state.",
    }


@router.post("/portal/version")
async def switch_portal_version(body: SwitchVersionRequest):
    """Switch the demo portal between Version 1 ('Apply Now') and Version 2 ('Start Application')."""
    if body.version not in (1, 2):
        raise HTTPException(status_code=400, detail="version must be 1 or 2")

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.post(
                f"{DEMO_PORTAL_URL}/version",
                json={"version": body.version},
            )
            result = r.json()
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Demo portal not reachable at {DEMO_PORTAL_URL}. "
                   f"Start it with: cd demo-portal && node server.js. Error: {exc}",
        )

    return {
        "switched_to": body.version,
        "button_text": result.get("apply_button_text"),
        "portal_url": DEMO_PORTAL_URL,
        "demo_note": (
            "Version 1 uses 'Apply Now' (what the agent learned). "
            "Version 2 uses 'Start Application' (will trigger recovery)."
            if body.version == 2
            else "Version 1 restored. Agent will use the learned workflow."
        ),
    }


@router.post("/reset")
async def reset_demo(db: AsyncSession = Depends(get_db)):
    """
    Full demo reset:
    - Delete all agent runs
    - Delete all workflow memories
    - Reset portal submissions
    - Keep the demo profile and scholarships
    """
    await db.execute(text("DELETE FROM run_steps"))
    await db.execute(text("DELETE FROM submission_evidence"))
    await db.execute(text("DELETE FROM agent_runs"))
    await db.execute(text("DELETE FROM workflow_memories"))
    await db.commit()

    # Reset portal
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            await client.post(f"{DEMO_PORTAL_URL}/reset")
            await client.post(f"{DEMO_PORTAL_URL}/version", json={"version": 1})
    except Exception:
        pass  # portal might not be running

    return {
        "status": "reset",
        "message": "Demo state cleared. Runs, steps, and workflows deleted. Portal reset to Version 1.",
    }


@router.get("/workflows")
async def list_demo_workflows(db: AsyncSession = Depends(get_db)):
    """List all workflow versions for the demo portal domain."""
    db.expire_all()
    result = await db.execute(
        select(WorkflowMemory).order_by(WorkflowMemory.version.desc())
    )
    memories = result.scalars().all()

    return {
        "count": len(memories),
        "workflows": [
            {
                "id": m.id,
                "domain": m.domain,
                "version": m.version,
                "status": m.status,
                "is_active": m.is_active,
                "version_reason": m.version_reason,
                "steps_count": len(json.loads(m.steps or "[]")),
                "recovery_events_count": len(json.loads(m.recovery_events or "[]")),
                "exec_stats": json.loads(m.exec_stats or "{}"),
                "created_at": m.created_at.isoformat(),
                "updated_at": m.updated_at.isoformat(),
            }
            for m in memories
        ],
    }
