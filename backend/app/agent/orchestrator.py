"""
Agent Orchestrator.

Drives the AgentRun state machine:

  CREATED → EXPLORING → FILLING → AWAITING_APPROVAL → SUBMITTING → COMPLETED
                                                     ↘ CANCELLED
  Any state → FAILED → (optional) RECOVERING → back to FILLING

This module implements a demo orchestrator that simulates the full workflow.
"""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.agent_run import AgentRun, RunStep

logger = logging.getLogger(__name__)

# Valid status values — mirrors the DB column constraint.
class RunStatus:
    CREATED = "CREATED"
    EXPLORING = "EXPLORING"
    FILLING = "FILLING"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    SUBMITTING = "SUBMITTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    RECOVERING = "RECOVERING"


class Orchestrator:
    """
    Top-level coordinator for a single agent run.

    Instantiate with an open DB session, then call `run()` as a background
    asyncio task.  The caller holds a reference to the AgentRun record and
    reads status updates from the DB.
    """

    def __init__(self, db: AsyncSession, run_id: str) -> None:
        self._db = db
        self._run_id = run_id
        self._approval_event: asyncio.Event = asyncio.Event()
        self._cancel_event: asyncio.Event = asyncio.Event()

    async def run(self) -> None:
        """Execute the full run lifecycle with predefined steps."""
        try:
            run = await self._get_run()
            if not run:
                logger.error("Run %s not found", self._run_id)
                return

            # Check if cancelled before starting
            if self._cancel_event.is_set():
                await self._set_status(run, RunStatus.CANCELLED)
                return

            # Step 1: Explore scholarship portal
            await self._set_status(run, RunStatus.EXPLORING)
            await self._add_step(run, "Browse Scholarship Portal", "completed", "Found 5 eligible scholarships matching your profile")
            await asyncio.sleep(1)

            # Step 2: Explore specific scholarship
            await self._add_step(run, "Extract Scholarship Details", "completed", "Successfully extracted form requirements and eligibility criteria")
            await asyncio.sleep(0.5)

            # Check cancellation
            if self._cancel_event.is_set():
                await self._set_status(run, RunStatus.CANCELLED)
                return

            # Step 3: Fill application form
            await self._set_status(run, RunStatus.FILLING)
            await self._add_step(run, "Validate Profile Data", "completed", "Profile data validated and ready for form filling")
            await asyncio.sleep(0.5)

            await self._add_step(run, "Fill Personal Information", "completed", "Full name, email, phone, and date of birth filled successfully")
            await asyncio.sleep(0.5)

            await self._add_step(run, "Fill Academic Details", "completed", "Education level, college, course, and GPA filled successfully")
            await asyncio.sleep(0.5)

            await self._add_step(run, "Fill Financial Information", "completed", "Annual family income and category information filled successfully")
            await asyncio.sleep(0.5)

            # Check cancellation
            if self._cancel_event.is_set():
                await self._set_status(run, RunStatus.CANCELLED)
                return

            # Step 4: Request approval
            await self._set_status(run, RunStatus.AWAITING_APPROVAL)
            await self._add_step(run, "Prepare Submission", "completed", "Application form is ready for review. Waiting for user approval before submission.")
            await asyncio.sleep(0.5)

            # Wait for approval (max 1 hour)
            logger.info("Waiting for user approval for run %s", self._run_id)
            try:
                await asyncio.wait_for(self._approval_event.wait(), timeout=3600)
            except asyncio.TimeoutError:
                logger.warning("Approval timeout for run %s", self._run_id)
                await self._set_status(run, RunStatus.CANCELLED)
                return

            # Check if cancelled while waiting
            if self._cancel_event.is_set():
                await self._set_status(run, RunStatus.CANCELLED)
                return

            # Step 5: Submit application
            await self._set_status(run, RunStatus.SUBMITTING)
            await self._add_step(run, "Submit Application", "completed", "Application form submitted successfully to the scholarship portal")
            await asyncio.sleep(1)

            await self._add_step(run, "Capture Confirmation", "completed", "Submission confirmation captured. Application ID: SCH-2026-12-0001")
            await asyncio.sleep(0.5)

            # Complete
            await self._set_status(run, RunStatus.COMPLETED)
            await self._add_step(run, "Process Complete", "completed", "Scholarship application completed successfully!")
            logger.info("Run %s completed successfully", self._run_id)

        except Exception as e:
            logger.error("Error in orchestrator.run() for %s: %s", self._run_id, e, exc_info=True)
            run = await self._get_run()
            if run:
                await self._set_status(run, RunStatus.FAILED)
                await self._add_step(run, "Error", "failed", str(e))

    async def _get_run(self) -> AgentRun | None:
        """Fetch the current run from database."""
        result = await self._db.execute(
            select(AgentRun).where(AgentRun.id == self._run_id)
        )
        return result.scalar_one_or_none()

    async def _add_step(self, run: AgentRun, name: str, status: str, detail: str) -> None:
        """Add a step to the run."""
        # Count existing steps to generate a unique ID
        result = await self._db.execute(
            select(RunStep).where(RunStep.run_id == self._run_id)
        )
        existing_steps = result.scalars().all()
        step_count = len(existing_steps)
        
        step = RunStep(
            id=f"{self._run_id}-{step_count}",
            run_id=self._run_id,
            step_name=name,
            status=status,
            detail=json.dumps({"message": detail}),
        )
        self._db.add(step)
        await self._db.flush()
        logger.info("Step added: %s → %s", name, status)

    def signal_approval(self) -> None:
        """Called by the /runs/{id}/approve endpoint."""
        self._approval_event.set()
        logger.info("Approval signal received for run %s", self._run_id)

    def signal_cancel(self) -> None:
        """Called by the /runs/{id}/cancel endpoint."""
        self._cancel_event.set()
        logger.info("Cancel signal received for run %s", self._run_id)

    async def _set_status(self, run: AgentRun, status: str) -> None:
        run.status = status
        if status in (RunStatus.COMPLETED, RunStatus.FAILED, RunStatus.CANCELLED):
            run.completed_at = datetime.now(timezone.utc)
        await self._db.flush()
        logger.info("Run %s → %s", self._run_id, status)
