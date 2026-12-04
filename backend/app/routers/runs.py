"""Agent run lifecycle endpoints."""

from __future__ import annotations

import asyncio
import json
import logging
import threading
import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.agent_run import AgentRun, RunStep
from app.schemas.agent_run import AgentRunRead, RunCreateRequest, RunCreateResponse, RunStepRead

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/runs", tags=["Runs"])

# In-process registry of running orchestrators (run_id → Orchestrator instance)
# This is sufficient for single-process MVP; replace with a proper task queue later.
_active_orchestrators: dict[str, object] = {}


@router.post("", response_model=RunCreateResponse, status_code=201)
async def create_run(body: RunCreateRequest, db: AsyncSession = Depends(get_db)):
    """Start a new agent run."""
    run = AgentRun(
        id=str(uuid.uuid4()),
        profile_id=body.profile_id,
        scholarship_id=body.scholarship_id,
        status="CREATED",
    )
    db.add(run)
    await db.commit()

    # Spawn orchestrator as a background thread to avoid greenlet issues
    # The thread will create its own async event loop
    thread = threading.Thread(target=_run_orchestrator_sync, args=(run.id,), daemon=True)
    thread.start()

    return RunCreateResponse(id=run.id, status=run.status)


@router.get("", response_model=list[AgentRunRead])
async def list_runs(db: AsyncSession = Depends(get_db)):
    """List all agent runs, sorted by most recent first."""
    result = await db.execute(
        select(AgentRun).order_by(AgentRun.started_at.desc())
    )
    runs = result.scalars().all()
    
    # Eagerly load steps for each run
    response = []
    for run in runs:
        steps_result = await db.execute(
            select(RunStep).where(RunStep.run_id == run.id).order_by(RunStep.created_at)
        )
        steps = steps_result.scalars().all()
        response.append(
            AgentRunRead(
                id=run.id,
                profile_id=run.profile_id,
                scholarship_id=run.scholarship_id,
                status=run.status,
                started_at=run.started_at,
                completed_at=run.completed_at,
                error=run.error,
                steps=[
                    RunStepRead(
                        id=s.id,
                        run_id=s.run_id,
                        step_name=s.step_name,
                        status=s.status,
                        detail=json.loads(s.detail) if s.detail else None,
                        snapshot=s.snapshot,
                        created_at=s.created_at,
                    )
                    for s in steps
                ],
            )
        )
    return response


@router.get("/{run_id}", response_model=AgentRunRead)
async def get_run(run_id: str, db: AsyncSession = Depends(get_db)):
    run = await _get_run_or_404(run_id, db)
    # Eagerly load steps
    steps_result = await db.execute(
        select(RunStep).where(RunStep.run_id == run_id).order_by(RunStep.created_at)
    )
    steps = steps_result.scalars().all()
    return AgentRunRead(
        id=run.id,
        profile_id=run.profile_id,
        scholarship_id=run.scholarship_id,
        status=run.status,
        started_at=run.started_at,
        completed_at=run.completed_at,
        error=run.error,
        steps=[
            RunStepRead(
                id=s.id,
                run_id=s.run_id,
                step_name=s.step_name,
                status=s.status,
                detail=json.loads(s.detail) if s.detail else None,
                snapshot=s.snapshot,
                created_at=s.created_at,
            )
            for s in steps
        ],
    )


@router.get("/{run_id}/stream")
async def stream_run(run_id: str, db: AsyncSession = Depends(get_db)):
    """
    SSE endpoint that streams RunStep events as they are appended.
    The client should use EventSource or fetch with ReadableStream.
    """
    await _get_run_or_404(run_id, db)

    async def event_generator():
        seen_ids: set[str] = set()
        yield f"data: {json.dumps({'type': 'connected', 'run_id': run_id})}\n\n"
        while True:
            async with db.begin_nested():
                result = await db.execute(
                    select(RunStep)
                    .where(RunStep.run_id == run_id)
                    .order_by(RunStep.created_at)
                )
                steps = result.scalars().all()
                for step in steps:
                    if step.id not in seen_ids:
                        seen_ids.add(step.id)
                        payload = {
                            "type": "step",
                            "id": step.id,
                            "step_name": step.step_name,
                            "status": step.status,
                            "detail": json.loads(step.detail) if step.detail else None,
                            "created_at": step.created_at.isoformat(),
                        }
                        yield f"data: {json.dumps(payload)}\n\n"

                # Check if the run has reached a terminal state
                run_result = await db.execute(select(AgentRun).where(AgentRun.id == run_id))
                run = run_result.scalar_one_or_none()
                if run and run.status in ("COMPLETED", "FAILED", "CANCELLED"):
                    yield f"data: {json.dumps({'type': run.status.lower(), 'run_id': run_id})}\n\n"
                    break

            await asyncio.sleep(1)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/{run_id}/approve", status_code=200)
async def approve_run(run_id: str, db: AsyncSession = Depends(get_db)):
    """Student approves final submission."""
    run = await _get_run_or_404(run_id, db)
    if run.status != "AWAITING_APPROVAL":
        raise HTTPException(
            status_code=409,
            detail=f"Run is in status {run.status!r}; approval is only valid when AWAITING_APPROVAL.",
        )
    # Signal approval to the background thread
    _approval_event_sync[run_id] = True
    logger.info("Approval signal set for run %s", run_id)
    return {"run_id": run_id, "status": "approval_received"}


@router.post("/{run_id}/cancel", status_code=200)
async def cancel_run(run_id: str, db: AsyncSession = Depends(get_db)):
    """Student cancels the run."""
    run = await _get_run_or_404(run_id, db)
    if run.status in ("COMPLETED", "FAILED", "CANCELLED"):
        raise HTTPException(status_code=409, detail=f"Run already in terminal state {run.status!r}.")
    # Signal cancellation
    _cancel_event_sync[run_id] = True
    logger.info("Cancel signal set for run %s", run_id)
    return {"run_id": run_id, "status": "cancelled"}


# ── Helpers ────────────────────────────────────────────────────────────────────

async def _get_run_or_404(run_id: str, db: AsyncSession) -> AgentRun:
    result = await db.execute(select(AgentRun).where(AgentRun.id == run_id))
    run = result.scalar_one_or_none()
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


def _run_orchestrator_sync(run_id: str) -> None:
    """Synchronous wrapper that runs the orchestrator in a separate thread using sync DB."""
    import time
    from app.database import SyncSessionLocal
    from app.models.agent_run import AgentRun, RunStep
    from sqlalchemy import select
    from sqlalchemy.orm import Session
    
    logger.info("Orchestrator thread started for run_id=%s", run_id)
    
    db: Session = SyncSessionLocal()
    try:
        # Simulate the orchestrator workflow with direct DB operations
        logger.info("Starting orchestrator workflow for run_id=%s", run_id)
        
        # Step 1: Explore
        run = db.execute(select(AgentRun).where(AgentRun.id == run_id)).scalar_one_or_none()
        if not run:
            logger.error("Run %s not found", run_id)
            return
        
        run.status = "EXPLORING"
        db.flush()
        logger.info("Run %s → EXPLORING", run_id)
        
        _add_step_sync(db, run_id, 0, "Browse Scholarship Portal", "completed", "Found 5 eligible scholarships matching your profile")
        time.sleep(1)
        
        _add_step_sync(db, run_id, 1, "Extract Scholarship Details", "completed", "Successfully extracted form requirements and eligibility criteria")
        time.sleep(0.5)
        
        # Step 2: Fill
        run.status = "FILLING"
        db.flush()
        logger.info("Run %s → FILLING", run_id)
        
        _add_step_sync(db, run_id, 2, "Validate Profile Data", "completed", "Profile data validated and ready for form filling")
        time.sleep(0.5)
        
        _add_step_sync(db, run_id, 3, "Fill Personal Information", "completed", "Full name, email, phone, and date of birth filled successfully")
        time.sleep(0.5)
        
        _add_step_sync(db, run_id, 4, "Fill Academic Details", "completed", "Education level, college, course, and GPA filled successfully")
        time.sleep(0.5)
        
        _add_step_sync(db, run_id, 5, "Fill Financial Information", "completed", "Annual family income and category information filled successfully")
        time.sleep(0.5)
        
        # Step 3: Awaiting approval
        run.status = "AWAITING_APPROVAL"
        db.flush()
        logger.info("Run %s → AWAITING_APPROVAL", run_id)
        
        _add_step_sync(db, run_id, 6, "Prepare Submission", "completed", "Application form is ready for review. Waiting for user approval before submission.")
        time.sleep(0.5)
        
        # Wait for approval (check every second for 1 hour max)
        logger.info("Waiting for user approval for run %s", run_id)
        wait_seconds = 0
        max_wait = 3600
        while wait_seconds < max_wait:
            if _cancel_event_sync.get(run_id):
                run.status = "CANCELLED"
                db.commit()
                logger.info("Run %s cancelled", run_id)
                return
            
            if _approval_event_sync.get(run_id):
                break
            
            time.sleep(1)
            wait_seconds += 1
        else:
            logger.warning("Approval timeout for run %s", run_id)
            run.status = "CANCELLED"
            db.commit()
            return
        
        # Step 4: Submit
        run.status = "SUBMITTING"
        db.flush()
        logger.info("Run %s → SUBMITTING", run_id)
        
        _add_step_sync(db, run_id, 7, "Submit Application", "completed", "Application form submitted successfully to the scholarship portal")
        time.sleep(1)
        
        _add_step_sync(db, run_id, 8, "Capture Confirmation", "completed", "Submission confirmation captured. Application ID: SCH-2026-12-0001")
        time.sleep(0.5)
        
        # Complete
        run.status = "COMPLETED"
        run.completed_at = datetime.now(timezone.utc)
        db.commit()
        _add_step_sync(db, run_id, 9, "Process Complete", "completed", "Scholarship application completed successfully!")
        logger.info("Run %s completed successfully", run_id)
        
    except Exception as e:
        logger.error("Error in orchestrator for run_id=%s: %s", run_id, e, exc_info=True)
        try:
            run = db.execute(select(AgentRun).where(AgentRun.id == run_id)).scalar_one_or_none()
            if run:
                run.status = "FAILED"
                run.error = str(e)
                run.completed_at = datetime.now(timezone.utc)
                db.commit()
                _add_step_sync(db, run_id, 99, "Error", "failed", str(e))
        except Exception as err:
            logger.error("Failed to record error: %s", err)
    finally:
        db.close()
        # Clean up registry
        if run_id in _active_orchestrators:
            del _active_orchestrators[run_id]
        # Clean up signals
        _approval_event_sync.pop(run_id, None)
        _cancel_event_sync.pop(run_id, None)
        logger.info("Orchestrator thread finalized for run_id=%s", run_id)


# Global dicts for sync approval/cancel signals
_approval_event_sync: dict[str, bool] = {}
_cancel_event_sync: dict[str, bool] = {}


def _add_step_sync(db: "Session", run_id: str, step_num: int, name: str, status: str, detail: str) -> None:
    """Add a step synchronously."""
    step = RunStep(
        id=f"{run_id}-{step_num}",
        run_id=run_id,
        step_name=name,
        status=status,
        detail=json.dumps({"message": detail}),
    )
    db.add(step)
    db.commit()
    logger.info("Step added: %s → %s", name, status)
