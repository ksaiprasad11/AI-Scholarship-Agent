"""
Workflow memory ORM model — stores learned portal workflows with full version history.

Each WorkflowMemory record is ONE version.  When a workflow is updated (via
recovery or re-exploration), a NEW record is inserted with version+1.
The previous record is kept for audit/rollback — its `superseded_by` column
points to the new record's ID.

Recovery events are stored as a JSON array in `recovery_events`.
Execution statistics are stored in `exec_stats`.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


class WorkflowMemory(Base):
    __tablename__ = "workflow_memories"

    # ── Identity ──────────────────────────────────────────────────────────────
    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)

    # Portal domain, e.g. "scholarships.gov.in"
    domain: Mapped[str] = mapped_column(String(512), index=True)
    scholarship_id: Mapped[str | None] = mapped_column(
        String, ForeignKey("scholarships.id", ondelete="SET NULL"), nullable=True
    )

    # ── Versioning ────────────────────────────────────────────────────────────
    # Monotonically increasing per (domain, scholarship_id) group.
    version: Mapped[int] = mapped_column(Integer, default=1)
    # ID of the record that replaced this one (None = current active version)
    superseded_by: Mapped[str | None] = mapped_column(String, nullable=True)
    # Whether this is the active (latest) version
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Short human-readable reason for this version being created
    version_reason: Mapped[str | None] = mapped_column(String(512), nullable=True)

    # ── Workflow content ──────────────────────────────────────────────────────
    # JSON array of WorkflowStep objects
    steps: Mapped[str | None] = mapped_column(Text)
    # LEARNED | RECOVERED | MANUAL
    status: Mapped[str] = mapped_column(String(30), default="LEARNED")

    # ── Recovery events ───────────────────────────────────────────────────────
    # JSON array of RecoveryEvent dicts — appended to when recovery runs
    recovery_events: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Execution statistics ──────────────────────────────────────────────────
    # JSON object: {runs_total, runs_success, runs_failed, last_run_at,
    #               last_success_at, last_failure_at, avg_steps_executed}
    exec_stats: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Timestamps ────────────────────────────────────────────────────────────
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )

    # ── Relationships ─────────────────────────────────────────────────────────
    scholarship: Mapped["Scholarship | None"] = relationship(  # noqa: F821
        "Scholarship", back_populates="workflow_memories"
    )

    def __repr__(self) -> str:
        return (
            f"<WorkflowMemory id={self.id!r} domain={self.domain!r} "
            f"v{self.version} active={self.is_active}>"
        )
