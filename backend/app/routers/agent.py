"""
Agent execution endpoints.

POST /agent/run   — start a natural-language agent run
GET  /agent/runs/{id} — get full execution state including plan

These sit alongside the existing /runs endpoints (which handle the
scholarship-specific run lifecycle for the approval/SSE flow).
"""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.agent_run import AgentRun, RunStep
from app.agent.service import AgentService, get_active_run
from app.agent.state import AgentStatus

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/agent", tags=["Agent"])


# ── Request / Response schemas ─────────────────────────────────────────────────

class AgentRunRequest(BaseModel):
    """Natural-language request to the agent."""
    profile_id: str = Field(description="The student profile to use.")
    request: str = Field(
        description=(
            "Natural-language instruction. Examples:\n"
            "  'Find scholarships I am eligible for.'\n"
            "  'Find scholarships for my B.Tech CSE profile.'\n"
            "  'Prepare the application for Post-Matric SC scholarship.'\n"
            "  'Am I eligible for the Central Sector scholarship?'"
        )
    )
    scholarship_id: str | None = Field(
        None,
        description="Optional scholarship ID. Required for prepare_application intent.",
    )


class AgentRunResponse(BaseModel):
    """Returned immediately after the run is created."""
    run_id: str
    status: str
    message: str


class StepDetail(BaseModel):
    id: str
    step_name: str
    status: str
    detail: Any | None
    created_at: str


class AgentRunState(BaseModel):
    """Full execution state returned by GET /agent/runs/{id}."""
    run_id: str
    profile_id: str
    scholarship_id: str | None
    status: str
    user_request: str | None
    plan: dict[str, Any] | None
    steps: list[StepDetail]
    error: str | None
    started_at: str
    completed_at: str | None


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/run", response_model=AgentRunResponse, status_code=202)
async def start_agent_run(
    body: AgentRunRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Accept a natural-language request and start an agent run asynchronously.

    Returns immediately with a run_id.  Poll GET /agent/runs/{id} for progress.
    """
    run_id = str(uuid.uuid4())

    run = AgentRun(
        id=run_id,
        profile_id=body.profile_id,
        scholarship_id=body.scholarship_id or "",
        status=AgentStatus.CREATED.value,
    )
    db.add(run)
    # Commit NOW so the background session can see the row immediately.
    await db.commit()

    # Build the service and register it before the background task fires.
    svc = AgentService(
        run_id=run_id,
        profile_id=body.profile_id,
        scholarship_id=body.scholarship_id,
        user_request=body.request,
    )
    from app.agent.service import _active_runs
    _active_runs[run_id] = svc

    # BackgroundTasks runs after the response is delivered.
    # The DB row is already committed so the background session will find it.
    background_tasks.add_task(svc._run)

    return AgentRunResponse(
        run_id=run_id,
        status=AgentStatus.CREATED.value,
        message="Agent run started. Poll GET /agent/runs/{run_id} for progress.",
    )


@router.get("/runs/{run_id}", response_model=AgentRunState)
async def get_agent_run(run_id: str, db: AsyncSession = Depends(get_db)):
    """
    Get the full execution state for an agent run, including:
    - Current status
    - Execution plan (goal, intent, all steps with their results)
    - Step-by-step log
    - Error if failed
    """
    # Expire all cached objects so we always read fresh data from disk
    db.expire_all()

    result = await db.execute(select(AgentRun).where(AgentRun.id == run_id))
    run = result.scalar_one_or_none()
    if run is None:
        raise HTTPException(status_code=404, detail="Agent run not found")

    # Load steps
    steps_result = await db.execute(
        select(RunStep).where(RunStep.run_id == run_id).order_by(RunStep.created_at)
    )
    steps = steps_result.scalars().all()

    # Parse plan if stored
    plan_data: dict | None = None
    if hasattr(run, "plan") and run.plan:
        try:
            plan_data = json.loads(run.plan)
        except (json.JSONDecodeError, TypeError):
            pass

    # Try to get user_request from in-memory service or plan
    user_request: str | None = None
    active = get_active_run(run_id)
    if active:
        user_request = active._state.user_request
    elif plan_data:
        user_request = plan_data.get("goal")

    return AgentRunState(
        run_id=run.id,
        profile_id=run.profile_id,
        scholarship_id=run.scholarship_id if run.scholarship_id else None,
        status=run.status,
        user_request=user_request,
        plan=plan_data,
        steps=[
            StepDetail(
                id=s.id,
                step_name=s.step_name,
                status=s.status,
                detail=json.loads(s.detail) if s.detail else None,
                created_at=s.created_at.isoformat(),
            )
            for s in steps
        ],
        error=run.error,
        started_at=run.started_at.isoformat(),
        completed_at=run.completed_at.isoformat() if run.completed_at else None,
    )


@router.post("/runs/{run_id}/approve", status_code=200)
async def approve_agent_run(run_id: str, db: AsyncSession = Depends(get_db)):
    """
    Student approves the filled form — agent will proceed to submit.

    SAFETY: This is the only code path that can trigger submission.
    The agent cannot submit without this explicit human action.
    """
    result = await db.execute(select(AgentRun).where(AgentRun.id == run_id))
    run = result.scalar_one_or_none()
    if run is None:
        raise HTTPException(status_code=404, detail="Agent run not found")

    if run.status not in (
        AgentStatus.WAITING_FOR_APPROVAL.value,
        AgentStatus.AWAITING_APPROVAL.value,
    ):
        raise HTTPException(
            status_code=409,
            detail=f"Run status is {run.status!r}. Approval only valid when WAITING_FOR_APPROVAL.",
        )

    svc = get_active_run(run_id)
    if svc:
        svc.signal_approval()
    else:
        raise HTTPException(
            status_code=409,
            detail="No active agent for this run. The run may have timed out.",
        )

    return {"run_id": run_id, "status": "approval_received"}


@router.post("/runs/{run_id}/cancel", status_code=200)
async def cancel_agent_run(run_id: str, db: AsyncSession = Depends(get_db)):
    """Cancel an in-progress agent run."""
    result = await db.execute(select(AgentRun).where(AgentRun.id == run_id))
    run = result.scalar_one_or_none()
    if run is None:
        raise HTTPException(status_code=404, detail="Agent run not found")

    if run.status in (AgentStatus.COMPLETED.value, AgentStatus.FAILED.value,
                      AgentStatus.CANCELLED.value):
        raise HTTPException(
            status_code=409,
            detail=f"Run is already in terminal state {run.status!r}.",
        )

    svc = get_active_run(run_id)
    if svc:
        svc.signal_cancel()
    else:
        # No active service — mark directly
        run.status = AgentStatus.CANCELLED.value
        from datetime import datetime, timezone
        run.completed_at = datetime.now(timezone.utc)
        await db.flush()

    return {"run_id": run_id, "status": "cancellation_requested"}
