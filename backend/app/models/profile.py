"""Student profile ORM model.

New scholarship-eligibility fields added (all nullable — no forced disclosure):
  state, district, gender, category, religion,
  education_level, college_name, college_type, university,
  course, branch, current_year, total_years,
  percentage, cgpa, twelfth_percentage, tenth_percentage,
  annual_income, is_differently_abled, domicile_state,
  phone, email (optional contact — never required).

Existing columns are kept unchanged for backward compatibility.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, Integer, String, Text, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


class Profile(Base):
    __tablename__ = "profiles"

    # ── Identity ──────────────────────────────────────────────────────────────
    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )

    # ── Personal information ──────────────────────────────────────────────────
    full_name: Mapped[str | None] = mapped_column(String(255))
    dob: Mapped[str | None] = mapped_column(String(20))         # ISO date string YYYY-MM-DD
    gender: Mapped[str | None] = mapped_column(String(20))      # male|female|other|prefer_not_to_say
    nationality: Mapped[str | None] = mapped_column(String(100))
    domicile_state: Mapped[str | None] = mapped_column(String(100))  # state for domicile scholarships
    state: Mapped[str | None] = mapped_column(String(100))      # current residential state
    district: Mapped[str | None] = mapped_column(String(100))   # current residential district
    phone: Mapped[str | None] = mapped_column(String(20))       # optional — for portal pre-fill
    email: Mapped[str | None] = mapped_column(String(255))      # optional — for portal pre-fill

    # ── Social/category (required by many Indian scholarships) ────────────────
    # category: general|obc|obc_ncl|sc|st|ews|minority — stored as plain string
    category: Mapped[str | None] = mapped_column(String(30))
    religion: Mapped[str | None] = mapped_column(String(50))
    is_differently_abled: Mapped[bool | None] = mapped_column(Boolean)

    # ── Academic background ───────────────────────────────────────────────────
    # education_level: 10th|12th|diploma|ug|pg|phd
    education_level: Mapped[str | None] = mapped_column(String(30))
    college_name: Mapped[str | None] = mapped_column(String(512))
    college_type: Mapped[str | None] = mapped_column(String(50))  # government|private|aided|deemed
    university: Mapped[str | None] = mapped_column(String(512))
    course: Mapped[str | None] = mapped_column(String(255))     # e.g. B.Tech, MBBS, BA
    branch: Mapped[str | None] = mapped_column(String(255))     # e.g. Computer Science
    current_year: Mapped[int | None] = mapped_column(Integer)   # 1, 2, 3, 4, ...
    total_years: Mapped[int | None] = mapped_column(Integer)    # duration of the course

    # Scores — percentage (0-100) is the primary scale used by Indian scholarships
    percentage: Mapped[float | None] = mapped_column(Float)     # latest semester/year %
    cgpa: Mapped[float | None] = mapped_column(Float)           # on 10-point scale (most common)
    # Legacy 4-point GPA kept for compatibility
    gpa: Mapped[float | None] = mapped_column(Float)
    twelfth_percentage: Mapped[float | None] = mapped_column(Float)
    tenth_percentage: Mapped[float | None] = mapped_column(Float)

    # These two are kept from original model (field = broad subject area, degree = qualification level)
    field: Mapped[str | None] = mapped_column(String(255))
    degree: Mapped[str | None] = mapped_column(String(50))      # bachelor|master|phd|other

    # ── Financial information ─────────────────────────────────────────────────
    # Annual family income in INR (most Indian scholarships use INR thresholds)
    annual_income: Mapped[int | None] = mapped_column(Integer)

    # ── JSON-encoded fields (kept from original model) ────────────────────────
    languages: Mapped[str | None] = mapped_column(Text)         # JSON array of strings
    activities: Mapped[str | None] = mapped_column(Text)        # JSON array of strings
    essays: Mapped[str | None] = mapped_column(Text)            # JSON object {prompt: text}
    financial: Mapped[str | None] = mapped_column(Text)         # JSON object (legacy)

    # ── Relationships ─────────────────────────────────────────────────────────
    documents: Mapped[list["Document"]] = relationship(  # noqa: F821
        "Document", back_populates="profile", cascade="all, delete-orphan"
    )
    agent_runs: Mapped[list["AgentRun"]] = relationship(  # noqa: F821
        "AgentRun", back_populates="profile", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Profile id={self.id!r} name={self.full_name!r}>"
