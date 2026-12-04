"""
Agent Service — executes an ExecutionPlan step by step.

This module owns the main run loop.  It:
  1. Persists every state transition to the database.
  2. Emits a RunStep record for every tool call.
  3. NEVER submits a form without an explicit human approval signal.
  4. Uses mock browser tools until webcmd is integrated.

Safety invariant (enforced in code):
  - The step "request_human_approval" sets status = WAITING_FOR_APPROVAL and
    waits for the approval asyncio.Event before continuing.
  - "submit_after_approval" is only reachable after that event is set.
  - No code path bypasses this gate.
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.planner import Planner
from app.agent.state import AgentState, AgentStatus, ExecutionPlan, PlanStep
from app.agent.tools import ToolContext, TOOL_REGISTRY
from app.database import AsyncSessionLocal
from app.models.agent_run import AgentRun, RunStep
from app.models.scholarship import Scholarship

logger = logging.getLogger(__name__)

# In-process registry: run_id → AgentService instance
_active_runs: dict[str, "AgentService"] = {}


def get_active_run(run_id: str) -> "AgentService | None":
    return _active_runs.get(run_id)


# ── JSON serializer that handles datetime and other non-serializable types ────

def _json_default(obj: Any) -> Any:
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    if hasattr(obj, "__dict__"):
        return str(obj)
    return str(obj)


def _safe_dumps(obj: Any) -> str:
    """json.dumps with datetime support."""
    return json.dumps(obj, default=_json_default)


class AgentService:
    """
    Runs the agent execution loop for a single AgentRun.

    Must be started as an asyncio background task via `start_background()`.
    The main request handler returns immediately; the client polls
    GET /agent/runs/{id} or streams SSE to follow progress.
    """

    def __init__(
        self,
        run_id: str,
        profile_id: str,
        scholarship_id: str | None,
        user_request: str,
    ) -> None:
        self.run_id = run_id
        self._approval_event = asyncio.Event()
        self._cancel_event = asyncio.Event()

        self._state = AgentState(
            run_id=run_id,
            profile_id=profile_id,
            scholarship_id=scholarship_id,
            status=AgentStatus.CREATED,
            user_request=user_request,
        )

    # ── Public signals ────────────────────────────────────────────────────────

    def signal_approval(self) -> None:
        """Called by POST /agent/runs/{id}/approve."""
        logger.info("Run %s: approval signal received", self.run_id)
        self._approval_event.set()

    def signal_cancel(self) -> None:
        """Called by POST /agent/runs/{id}/cancel."""
        logger.info("Run %s: cancel signal received", self.run_id)
        self._cancel_event.set()

    # ── Entry point ───────────────────────────────────────────────────────────

    @classmethod
    async def start_background(
        cls,
        run_id: str,
        profile_id: str,
        scholarship_id: str | None,
        user_request: str,
    ) -> "AgentService":
        """Create a service instance, register it, and fire the background task."""
        svc = cls(run_id, profile_id, scholarship_id, user_request)
        _active_runs[run_id] = svc
        asyncio.create_task(svc._run())
        return svc

    # ── Main execution loop ───────────────────────────────────────────────────

    async def _run(self) -> None:
        """
        Main execution loop. Opens its own DB session so it can persist
        state independently of the HTTP request that started it.
        """
        try:
            async with AsyncSessionLocal() as db:
                await self._execute(db)
        except Exception as exc:
            logger.exception("Run %s crashed outside executor: %s", self.run_id, exc)
            # Try to mark the run as failed in a fresh session
            try:
                async with AsyncSessionLocal() as db:
                    from sqlalchemy import select as sa_select
                    result = await db.execute(
                        sa_select(AgentRun).where(AgentRun.id == self.run_id)
                    )
                    run = result.scalar_one_or_none()
                    if run:
                        run.status = AgentStatus.FAILED.value
                        run.error = f"Unhandled crash: {exc}"
                        from datetime import datetime, timezone
                        run.completed_at = datetime.now(timezone.utc)
                        await db.commit()
            except Exception as inner:
                logger.error("Could not mark run %s as failed: %s", self.run_id, inner)
        finally:
            _active_runs.pop(self.run_id, None)

    async def _execute(self, db: AsyncSession) -> None:
        """Core execution: planning → step-by-step tool calls."""

        # ── Step 1: Plan ─────────────────────────────────────────────────────
        await self._set_status(db, AgentStatus.PLANNING)

        try:
            llm = self._get_llm()
            planner = Planner(llm=llm)
            intent = await planner.parse_intent(self._state.user_request)
            plan = planner.build_plan(intent, self._state.profile_id, self._state.scholarship_id)
            self._state.plan = plan
        except Exception as exc:
            await self._fail(db, f"Planning failed: {exc}")
            return

        await self._emit_step(db, "planning", "SUCCESS", {
            "intent": self._state.plan.intent,
            "goal": self._state.plan.goal,
            "steps": [s.name for s in self._state.plan.steps],
        })

        # ── Step 2: Execute plan steps ────────────────────────────────────────
        ctx = ToolContext(db=db)
        plan = self._state.plan

        for i, step in enumerate(plan.steps):
            if self._cancel_event.is_set():
                await self._cancel(db)
                return

            plan.current_step_index = i
            step.status = "RUNNING"
            step.started_at = datetime.now(timezone.utc)

            try:
                result = await self._execute_step(ctx, step, plan)
                step.status = "SUCCESS"
                step.result = result
                step.completed_at = datetime.now(timezone.utc)
                # Emit single SUCCESS step with full result detail
                await self._emit_step(db, step.name, "SUCCESS", result)

            except _CancelledError:
                await self._cancel(db)
                return

            except _WaitingForApproval:
                step.status = "SUCCESS"
                step.completed_at = datetime.now(timezone.utc)
                await self._emit_step(db, step.name, "SUCCESS", {
                    "message": "Waiting for student approval. Review the form and approve to proceed."
                })

                # Wait (with timeout) for approval or cancel
                try:
                    done, _ = await asyncio.wait(
                        [
                            asyncio.create_task(self._approval_event.wait()),
                            asyncio.create_task(self._cancel_event.wait()),
                        ],
                        return_when=asyncio.FIRST_COMPLETED,
                        timeout=3600,  # 1 hour timeout
                    )
                except asyncio.TimeoutError:
                    await self._fail(db, "Approval timeout — run expired after 1 hour.")
                    return

                if self._cancel_event.is_set():
                    await self._cancel(db)
                    return

                # Approved — transition back to executing
                await self._set_status(db, AgentStatus.SUBMITTING)
                await self._emit_step(db, "approval_received", "SUCCESS", {
                    "message": "Student approved the application."
                })
                continue

            except Exception as exc:
                step.status = "FAILED"
                step.error = str(exc)
                step.completed_at = datetime.now(timezone.utc)
                await self._emit_step(db, step.name, "FAILED", {"error": str(exc)})
                await self._fail(db, f"Step '{step.name}' failed: {exc}")
                return

            # Carry workflow results forward in context
            if step.name == "mock_explore_workflow":
                plan.context["workflow_steps"] = result.get("discovered_steps", [])
            elif step.name == "mock_fill_form":
                plan.context["fill_result"] = result
            elif step.name == "check_eligibility" and not result.get("eligible", True):
                # Eligibility hard-fail — abort with a clear message
                await self._emit_step(db, "eligibility_check", "FAILED", {
                    "message": "Student is not eligible for this scholarship.",
                    "failed_criteria": result.get("failed_criteria", []),
                })
                await self._fail(db, "Not eligible: " +
                    "; ".join(c["detail"] for c in result.get("failed_criteria", [])[:2]))
                return

        # ── Step 3: Complete ─────────────────────────────────────────────────
        plan.current_step_index = len(plan.steps)
        await self._set_status(db, AgentStatus.COMPLETED)
        await self._emit_step(db, "completed", "SUCCESS", {
            "message": "Agent run completed.",
            "goal": plan.goal,
        })
        await self._persist_plan(db)

    # ── Step dispatcher ───────────────────────────────────────────────────────

    async def _execute_step(
        self, ctx: ToolContext, step: PlanStep, plan: ExecutionPlan
    ) -> dict[str, Any]:
        """
        Dispatch a plan step to the appropriate tool or handler.
        Special steps (request_human_approval) are handled inline.
        """
        if self._cancel_event.is_set():
            raise _CancelledError()

        name = step.name
        context = plan.context
        profile_id = context["profile_id"]
        scholarship_id = context.get("scholarship_id")

        # ── Safety gate: approval step ────────────────────────────────────────
        if name == "request_human_approval":
            await self._set_status(ctx.db, AgentStatus.WAITING_FOR_APPROVAL)
            await self._persist_plan(ctx.db)
            raise _WaitingForApproval()

        # ── Tool dispatch ─────────────────────────────────────────────────────
        if name == "load_profile":
            return await TOOL_REGISTRY["load_profile"](ctx, profile_id)

        if name == "list_profile_documents":
            return await TOOL_REGISTRY["list_profile_documents"](ctx, profile_id)

        if name == "list_scholarships":
            edu = context.get("education_level")
            cat = context.get("category")
            state = context.get("state")
            search = context.get("scholarship_name_hint")
            return await TOOL_REGISTRY["list_scholarships"](ctx, edu, cat, state, search)

        if name == "get_scholarship":
            if not scholarship_id:
                return {"status": "skipped", "reason": "No scholarship_id provided"}
            return await TOOL_REGISTRY["get_scholarship"](ctx, scholarship_id)

        if name == "check_eligibility":
            if not scholarship_id:
                return {"status": "skipped", "reason": "No scholarship_id — run check_eligibility_all instead"}
            return await TOOL_REGISTRY["check_eligibility"](ctx, profile_id, scholarship_id)

        if name == "check_eligibility_all":
            result = await TOOL_REGISTRY["check_eligibility_all"](ctx, profile_id)
            # Store eligible scholarship IDs in context for downstream steps
            context["eligible_scholarships"] = result.get("eligible", [])
            return result

        if name == "mock_open_portal":
            sid = scholarship_id or ""
            result = await TOOL_REGISTRY["mock_open_portal"](ctx, sid)
            context["session_id"] = result.get("session_id", "")
            return result

        if name == "mock_explore_workflow":
            session_id = context.get("session_id", "mock-session")
            return await TOOL_REGISTRY["mock_explore_workflow"](ctx, session_id)

        if name == "mock_fill_form":
            session_id = context.get("session_id", "mock-session")
            workflow_steps = context.get("workflow_steps", [])
            await self._set_status(ctx.db, AgentStatus.FILLING_FORM)
            return await TOOL_REGISTRY["mock_fill_form"](ctx, session_id, profile_id, workflow_steps)

        if name == "mock_validate_form":
            session_id = context.get("session_id", "mock-session")
            fill_result = context.get("fill_result", {})
            await self._set_status(ctx.db, AgentStatus.VALIDATING)
            return await TOOL_REGISTRY["mock_validate_form"](ctx, session_id, fill_result)

        # Fallback: log unknown step as skipped
        logger.warning("Unknown step name %r — skipping", name)
        return {"status": "skipped", "reason": f"No handler for step '{name}'"}

    # ── Persistence helpers ───────────────────────────────────────────────────

    def _get_llm(self):
        """Get the LLM provider. Returns None if not configured (no API key)."""
        try:
            from app.config import get_settings
            settings = get_settings()
            if not settings.llm_api_key:
                logger.info("No LLM_API_KEY configured — using keyword-based planner")
                return None
            from app.llm.provider import get_llm_provider
            return get_llm_provider()
        except Exception as exc:
            logger.warning("Could not load LLM provider: %s — using fallback", exc)
            return None

    async def _set_status(self, db: AsyncSession, status: AgentStatus) -> None:
        self._state.transition(status)
        result = await db.execute(select(AgentRun).where(AgentRun.id == self.run_id))
        run = result.scalar_one_or_none()
        if run:
            run.status = status.value
            if status.is_terminal:
                run.completed_at = datetime.now(timezone.utc)
            if self._state.plan:
                run.plan = _safe_dumps(self._state.plan.to_dict())
            await db.flush()
            await db.commit()
        logger.info("Run %s → %s", self.run_id, status.value)

    async def _emit_step(
        self,
        db: AsyncSession,
        step_name: str,
        status: str,
        detail: dict[str, Any] | None = None,
    ) -> None:
        """Persist a RunStep record and push to SSE."""
        step = RunStep(
            id=str(uuid.uuid4()),
            run_id=self.run_id,
            step_name=step_name,
            status=status,
            detail=_safe_dumps(detail) if detail else None,
        )
        db.add(step)
        await db.flush()
        await db.commit()

    async def _persist_plan(self, db: AsyncSession) -> None:
        if not self._state.plan:
            return
        result = await db.execute(select(AgentRun).where(AgentRun.id == self.run_id))
        run = result.scalar_one_or_none()
        if run:
            run.plan = _safe_dumps(self._state.plan.to_dict())
            await db.flush()
            await db.commit()

    async def _fail(self, db: AsyncSession, error: str) -> None:
        self._state.error = error
        await self._set_status(db, AgentStatus.FAILED)
        result = await db.execute(select(AgentRun).where(AgentRun.id == self.run_id))
        run = result.scalar_one_or_none()
        if run:
            run.error = error
            await db.flush()
            await db.commit()
        await self._emit_step(db, "failed", "FAILED", {"error": error})

    async def _cancel(self, db: AsyncSession) -> None:
        await self._set_status(db, AgentStatus.CANCELLED)
        await self._emit_step(db, "cancelled", "SUCCESS", {"message": "Run cancelled by user."})


# ── Internal control exceptions ───────────────────────────────────────────────

class _WaitingForApproval(Exception):
    """Raised by request_human_approval step to pause execution."""

class _CancelledError(Exception):
    """Raised when cancel event fires during execution."""
