"""Pydantic schemas for student profiles.

Validation rules:
- All fields are optional (nullable) — never force disclosure.
- Fields with enum constraints use Literal so the API docs show allowed values.
- Numeric ranges are enforced where meaningful (percentage 0-100, cgpa 0-10, etc.).
- Email and phone are validated loosely — strict regex is skipped to avoid
  blocking non-standard formats used in Indian portals.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


# ── Allowed enum values ───────────────────────────────────────────────────────

GenderType = Literal["male", "female", "other", "prefer_not_to_say"]

CategoryType = Literal[
    "general", "obc", "obc_ncl", "sc", "st", "ews", "minority", "other"
]

EducationLevelType = Literal["10th", "12th", "diploma", "ug", "pg", "phd", "other"]

DegreeType = Literal["bachelor", "master", "phd", "diploma", "other"]

CollegeType = Literal["government", "private", "aided", "deemed", "central", "other"]


class ProfileBase(BaseModel):
    """Shared fields for create / update / read.  All fields are optional."""

    # ── Personal ──────────────────────────────────────────────────────────────
    full_name: str | None = Field(
        None, max_length=255, description="Student's full legal name"
    )
    dob: str | None = Field(
        None, description="Date of birth — ISO format YYYY-MM-DD"
    )
    gender: GenderType | None = Field(
        None, description="Gender (optional)"
    )
    nationality: str | None = Field(
        None, max_length=100, description="e.g. Indian"
    )
    domicile_state: str | None = Field(
        None, max_length=100,
        description="State of domicile (used for state-specific scholarships)"
    )
    state: str | None = Field(
        None, max_length=100, description="Current residential state"
    )
    district: str | None = Field(
        None, max_length=100, description="Current residential district"
    )
    phone: str | None = Field(
        None, max_length=20,
        description="Mobile number (optional — used for portal auto-fill only)"
    )
    email: str | None = Field(
        None, max_length=255,
        description="Email address (optional — used for portal auto-fill only)"
    )

    # ── Social / category ─────────────────────────────────────────────────────
    category: CategoryType | None = Field(
        None,
        description="Caste/social category required by most Indian scholarships"
    )
    religion: str | None = Field(
        None, max_length=50,
        description="Religion (optional — required by some minority scholarships)"
    )
    is_differently_abled: bool | None = Field(
        None, description="Whether the student has a disability"
    )

    # ── Academic ──────────────────────────────────────────────────────────────
    education_level: EducationLevelType | None = Field(
        None, description="Highest / current education level"
    )
    college_name: str | None = Field(None, max_length=512, description="Name of institution")
    college_type: CollegeType | None = Field(None, description="Type of institution")
    university: str | None = Field(None, max_length=512, description="Affiliating university")
    course: str | None = Field(
        None, max_length=255, description="Degree programme name, e.g. B.Tech, MBBS"
    )
    branch: str | None = Field(
        None, max_length=255, description="Specialisation / branch, e.g. Computer Science"
    )
    current_year: int | None = Field(
        None, ge=1, le=10, description="Current year of the programme (1-based)"
    )
    total_years: int | None = Field(
        None, ge=1, le=10, description="Total duration of the programme in years"
    )

    # Scores
    percentage: float | None = Field(
        None, ge=0.0, le=100.0,
        description="Latest academic percentage (0-100)"
    )
    cgpa: float | None = Field(
        None, ge=0.0, le=10.0,
        description="CGPA on a 10-point scale (most Indian universities)"
    )
    gpa: float | None = Field(
        None, ge=0.0, le=4.0,
        description="GPA on a 4-point scale (international / some Indian universities)"
    )
    twelfth_percentage: float | None = Field(
        None, ge=0.0, le=100.0, description="12th standard percentage"
    )
    tenth_percentage: float | None = Field(
        None, ge=0.0, le=100.0, description="10th standard percentage"
    )

    # Legacy / general academic
    field: str | None = Field(None, max_length=255, description="Broad field of study")
    degree: DegreeType | None = Field(None, description="Qualification level")

    # ── Financial ─────────────────────────────────────────────────────────────
    annual_income: int | None = Field(
        None, ge=0,
        description="Annual family income in INR"
    )

    # ── Miscellaneous ─────────────────────────────────────────────────────────
    languages: list[str] | None = Field(
        None, description="Languages known"
    )
    activities: list[str] | None = Field(
        None, description="Extracurricular activities and awards"
    )
    essays: dict[str, str] | None = Field(
        None, description="Essay responses keyed by prompt name"
    )
    financial: dict[str, Any] | None = Field(
        None, description="Additional financial details (legacy / freeform)"
    )

    # ── Validators ────────────────────────────────────────────────────────────

    @field_validator("dob", mode="before")
    @classmethod
    def validate_dob(cls, v: Any) -> Any:
        if v is None or v == "":
            return None
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(v)):
            raise ValueError("dob must be in YYYY-MM-DD format")
        return v

    @field_validator("phone", mode="before")
    @classmethod
    def validate_phone(cls, v: Any) -> Any:
        if v is None or v == "":
            return None
        cleaned = re.sub(r"[\s\-\(\)\+]", "", str(v))
        if not re.match(r"^\d{7,15}$", cleaned):
            raise ValueError("phone must contain 7-15 digits")
        return str(v)  # store as entered

    @field_validator("email", mode="before")
    @classmethod
    def validate_email(cls, v: Any) -> Any:
        if v is None or v == "":
            return None
        if "@" not in str(v):
            raise ValueError("email must contain @")
        return str(v)

    @field_validator("full_name", mode="before")
    @classmethod
    def validate_full_name(cls, v: Any) -> Any:
        if v is None or v == "":
            return None
        if len(str(v).strip()) < 2:
            raise ValueError("full_name must be at least 2 characters")
        return str(v).strip()

    @model_validator(mode="after")
    def validate_year_within_course(self) -> "ProfileBase":
        if (
            self.current_year is not None
            and self.total_years is not None
            and self.current_year > self.total_years
        ):
            raise ValueError("current_year cannot exceed total_years")
        return self


class ProfileCreate(ProfileBase):
    """Request body for creating a new profile."""
    pass


class ProfileUpdate(ProfileBase):
    """Request body for updating a profile — all fields remain optional."""
    pass


class ProfileRead(ProfileBase):
    """Response schema — includes server-set fields."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime
    updated_at: datetime
