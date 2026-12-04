"""Scholarship catalog ORM model.

All eligibility fields are stored as first-class columns so the deterministic
eligibility engine can evaluate them without JSON parsing at query time.
List-valued fields (eligible_states, eligible_categories, eligible_courses,
eligible_branches, required_documents) are stored as JSON arrays in Text columns.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, Integer, String, Text, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Scholarship(Base):
    __tablename__ = "scholarships"

    # ── Identity ──────────────────────────────────────────────────────────────
    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    # ── Basic information ─────────────────────────────────────────────────────
    name: Mapped[str] = mapped_column(String(512))
    provider: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)

    # URLs
    website_url: Mapped[str | None] = mapped_column(String(2048))   # official info page
    application_url: Mapped[str | None] = mapped_column(String(2048))  # direct apply link
    source_url: Mapped[str | None] = mapped_column(String(2048))    # where data was sourced

    # ── Award ─────────────────────────────────────────────────────────────────
    amount: Mapped[str | None] = mapped_column(String(100))         # human-readable, e.g. "₹50,000/year"
    amount_value: Mapped[int | None] = mapped_column(Integer)       # numeric INR for sorting
    currency: Mapped[str | None] = mapped_column(String(10), default="INR")
    deadline: Mapped[str | None] = mapped_column(String(50))        # ISO date YYYY-MM-DD
    is_recurring: Mapped[bool] = mapped_column(Boolean, default=False)

    # ── Eligibility — education ───────────────────────────────────────────────
    # Minimum education level required: 10th|12th|diploma|ug|pg|phd
    min_education_level: Mapped[str | None] = mapped_column(String(30))
    # JSON array of accepted education levels (empty = all)
    eligible_education_levels: Mapped[str | None] = mapped_column(Text)
    # JSON array of accepted courses e.g. ["B.Tech","B.E.","B.Sc."]
    eligible_courses: Mapped[str | None] = mapped_column(Text)
    # JSON array of accepted branches e.g. ["Computer Science","IT"]
    eligible_branches: Mapped[str | None] = mapped_column(Text)

    # ── Eligibility — scores ──────────────────────────────────────────────────
    min_percentage: Mapped[float | None] = mapped_column(Float)     # 0-100
    min_cgpa: Mapped[float | None] = mapped_column(Float)           # 0-10
    min_twelfth_percentage: Mapped[float | None] = mapped_column(Float)
    min_tenth_percentage: Mapped[float | None] = mapped_column(Float)

    # ── Eligibility — demographics ────────────────────────────────────────────
    # JSON array of eligible state names (empty = all India)
    eligible_states: Mapped[str | None] = mapped_column(Text)
    # JSON array of eligible categories e.g. ["sc","st","obc"]
    eligible_categories: Mapped[str | None] = mapped_column(Text)
    # JSON array of eligible genders e.g. ["female"]
    eligible_genders: Mapped[str | None] = mapped_column(Text)
    eligible_nationality: Mapped[str | None] = mapped_column(String(100))
    # Whether scholarship is for differently-abled students specifically
    for_differently_abled: Mapped[bool | None] = mapped_column(Boolean)

    # ── Eligibility — financial ───────────────────────────────────────────────
    max_annual_income: Mapped[int | None] = mapped_column(Integer)  # INR
    min_annual_income: Mapped[int | None] = mapped_column(Integer)  # INR (for need-not-based)

    # ── Documents and additional rules ────────────────────────────────────────
    # JSON array of required document names
    required_documents: Mapped[str | None] = mapped_column(Text)
    # Free-text additional eligibility notes
    additional_rules: Mapped[str | None] = mapped_column(Text)

    # ── Demo flag ─────────────────────────────────────────────────────────────
    # Always True for seed/demo data; False only for verified live data
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)

    # ── Relationships ─────────────────────────────────────────────────────────
    agent_runs: Mapped[list["AgentRun"]] = relationship(  # noqa: F821
        "AgentRun", back_populates="scholarship"
    )
    workflow_memories: Mapped[list["WorkflowMemory"]] = relationship(  # noqa: F821
        "WorkflowMemory", back_populates="scholarship"
    )

    def __repr__(self) -> str:
        return f"<Scholarship id={self.id!r} name={self.name!r}>"
