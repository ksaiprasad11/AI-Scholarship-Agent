"""
Workflow memory persistence service.

Versioning model:
  - Each (domain, scholarship_id) group can have multiple WorkflowMemory rows.
  - `is_active=True` marks the current version.
  - When a new version is created, the old row's `superseded_by` is set and
    `is_active` is set to False.
  - `load()` always returns the active version.
  - `history()` returns all versions in order.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.workflow_memory import WorkflowMemory


class WorkflowService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    # ── Load ──────────────────────────────────────────────────────────────────

    async def load(
        self, domain: str, scholarship_id: str | None = None
    ) -> WorkflowMemory | None:
        """Return the active workflow version for a domain."""
        stmt = (
            select(WorkflowMemory)
            .where(WorkflowMemory.domain == domain)
            .where(WorkflowMemory.is_active == True)  # noqa: E712
        )
        if scholarship_id:
            stmt = stmt.where(WorkflowMemory.scholarship_id == scholarship_id)
        stmt = stmt.order_by(WorkflowMemory.version.desc()).limit(1)
        result = await self._db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id(self, memory_id: str) -> WorkflowMemory | None:
        result = await self._db.execute(
            select(WorkflowMemory).where(WorkflowMemory.id == memory_id)
        )
        return result.scalar_one_or_none()

    # ── Create / update ───────────────────────────────────────────────────────

    async def save(
        self,
        domain: str,
        steps: list[dict],
        scholarship_id: str | None = None,
        reason: str = "Initial workflow learned",
    ) -> WorkflowMemory:
        """Create or replace the active workflow for a domain."""
        existing = await self.load(domain, scholarship_id)

        if existing:
            # Deprecate old version
            existing.is_active = False
            existing.superseded_by = None  # will be set after new record created
            next_version = existing.version + 1
        else:
            next_version = 1

        memory = WorkflowMemory(
            id=str(uuid.uuid4()),
            domain=domain,
            scholarship_id=scholarship_id,
            version=next_version,
            is_active=True,
            version_reason=reason,
            status="LEARNED",
            steps=json.dumps(steps),
        )
        self._db.add(memory)
        await self._db.flush()

        if existing:
            existing.superseded_by = memory.id
            await self._db.flush()

        return memory

    async def create_version(
        self,
        memory_id: str,
        step_id: str,
        new_step: dict[str, Any],
        reason: str,
    ) -> WorkflowMemory:
        """
        Create a new workflow version by replacing a single step.
        Deactivates the old version and creates a new active one.
        """
        old = await self.get_by_id(memory_id)
        if old is None:
            raise ValueError(f"WorkflowMemory {memory_id!r} not found")

        steps: list[dict] = json.loads(old.steps or "[]")
        updated_steps = [
            new_step if s.get("step_id") == step_id else s
            for s in steps
        ]

        # Deactivate old
        old.is_active = False

        # Create new version
        new_memory = WorkflowMemory(
            id=str(uuid.uuid4()),
            domain=old.domain,
            scholarship_id=old.scholarship_id,
            version=old.version + 1,
            is_active=True,
            version_reason=reason,
            status="RECOVERED",
            steps=json.dumps(updated_steps),
        )
        self._db.add(new_memory)
        await self._db.flush()

        old.superseded_by = new_memory.id
        await self._db.flush()

        return new_memory

    async def update_step(
        self,
        memory_id: str,
        step_id: str,
        new_step: dict,
    ) -> WorkflowMemory:
        """In-place step update (used for minor corrections, not recovery)."""
        memory = await self.get_by_id(memory_id)
        if memory is None:
            raise ValueError(f"WorkflowMemory {memory_id!r} not found")

        steps: list[dict] = json.loads(memory.steps or "[]")
        steps = [new_step if s.get("step_id") == step_id else s for s in steps]
        memory.steps = json.dumps(steps)
        memory.version += 1
        memory.updated_at = datetime.now(timezone.utc)
        await self._db.flush()
        return memory

    # ── Recovery events ───────────────────────────────────────────────────────

    async def append_recovery_event(
        self, memory_id: str, event: dict[str, Any]
    ) -> None:
        """Append a recovery event to a workflow memory record."""
        memory = await self.get_by_id(memory_id)
        if memory is None:
            return
        events: list[dict] = json.loads(memory.recovery_events or "[]")
        events.append(event)
        memory.recovery_events = json.dumps(events)
        memory.updated_at = datetime.now(timezone.utc)
        await self._db.flush()

    # ── Execution statistics ──────────────────────────────────────────────────

    async def record_execution(
        self,
        memory_id: str,
        success: bool,
        steps_executed: int = 0,
    ) -> None:
        """Update execution statistics after a run completes."""
        memory = await self.get_by_id(memory_id)
        if memory is None:
            return

        stats: dict[str, Any] = json.loads(memory.exec_stats or "{}")
        now = datetime.now(timezone.utc).isoformat()

        stats["runs_total"] = stats.get("runs_total", 0) + 1
        stats["runs_success"] = stats.get("runs_success", 0) + (1 if success else 0)
        stats["runs_failed"] = stats.get("runs_failed", 0) + (0 if success else 1)
        stats["last_run_at"] = now

        if success:
            stats["last_success_at"] = now
        else:
            stats["last_failure_at"] = now

        # Rolling average of steps executed
        prev_avg = stats.get("avg_steps_executed", 0)
        total = stats["runs_total"]
        stats["avg_steps_executed"] = round(
            (prev_avg * (total - 1) + steps_executed) / total, 1
        )

        memory.exec_stats = json.dumps(stats)
        memory.updated_at = datetime.now(timezone.utc)
        await self._db.flush()

    # ── Query ─────────────────────────────────────────────────────────────────

    async def history(
        self, domain: str, scholarship_id: str | None = None
    ) -> list[WorkflowMemory]:
        """Return all versions for a domain, newest first."""
        stmt = (
            select(WorkflowMemory)
            .where(WorkflowMemory.domain == domain)
            .order_by(WorkflowMemory.version.desc())
        )
        if scholarship_id:
            stmt = stmt.where(WorkflowMemory.scholarship_id == scholarship_id)
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def list_all(self, domain: str | None = None) -> list[WorkflowMemory]:
        """List active workflows only."""
        stmt = (
            select(WorkflowMemory)
            .where(WorkflowMemory.is_active == True)  # noqa: E712
            .order_by(WorkflowMemory.updated_at.desc())
        )
        if domain:
            stmt = stmt.where(WorkflowMemory.domain == domain)
        result = await self._db.execute(stmt)
        return list(result.scalars().all())

    async def delete(self, memory_id: str) -> None:
        """Delete all versions for a domain group starting from this record."""
        memory = await self.get_by_id(memory_id)
        if memory:
            await self._db.delete(memory)
            await self._db.flush()
