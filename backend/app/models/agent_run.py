"""Agent run, run-step, and submission evidence ORM models."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


class AgentRun(Base):
    """Tracks the lifecycle of a single scholarship application attempt."""

    __tablename__ = "agent_runs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)

    profile_id: Mapped[str] = mapped_column(
        String, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    scholarship_id: Mapped[str] = mapped_column(
        String, ForeignKey("scholarships.id", ondelete="CASCADE"), nullable=False
    )

    # State machine values — see design.md §3.3
    status: Mapped[str] = mapped_column(String(30), default="CREATED")

    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Populated when status = FAILED
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    # JSON-serialised ExecutionPlan — updated after each state transition
    plan: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    profile: Mapped["Profile"] = relationship("Profile", back_populates="agent_runs")  # noqa: F821
    scholarship: Mapped["Scholarship"] = relationship("Scholarship", back_populates="agent_runs")  # noqa: F821
    steps: Mapped[list["RunStep"]] = relationship(
        "RunStep", back_populates="run", cascade="all, delete-orphan", order_by="RunStep.created_at"
    )
    evidence: Mapped[list["SubmissionEvidence"]] = relationship(
        "SubmissionEvidence", back_populates="run", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<AgentRun id={self.id!r} status={self.status!r}>"


class RunStep(Base):
    """A single step emitted during an agent run."""

    __tablename__ = "run_steps"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(
        String, ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    step_name: Mapped[str] = mapped_column(String(255))
    # RUNNING | SUCCESS | FAILED | SKIPPED
    status: Mapped[str] = mapped_column(String(20), default="RUNNING")
    # JSON detail payload (arbitrary step-specific data)
    detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    # URL or base64 screenshot from the browser
    snapshot: Mapped[str | None] = mapped_column(Text, nullable=True)

    run: Mapped["AgentRun"] = relationship("AgentRun", back_populates="steps")

    def __repr__(self) -> str:
        return f"<RunStep id={self.id!r} step={self.step_name!r} status={self.status!r}>"


class SubmissionEvidence(Base):
    """Captures confirmation content after a successful submission."""

    __tablename__ = "submission_evidence"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(
        String, ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False
    )
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    confirmation: Mapped[str | None] = mapped_column(Text)       # text extracted from confirmation page
    screenshot_path: Mapped[str | None] = mapped_column(String(1024))

    run: Mapped["AgentRun"] = relationship("AgentRun", back_populates="evidence")

    def __repr__(self) -> str:
        return f"<SubmissionEvidence id={self.id!r} run_id={self.run_id!r}>"
