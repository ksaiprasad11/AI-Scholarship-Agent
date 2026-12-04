"""Pydantic schemas for scholarships and eligibility results."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ScholarshipRead(BaseModel):
    """Full scholarship record returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime

    # Basic info
    name: str
    provider: str | None = None
    description: str | None = None
    website_url: str | None = None
    application_url: str | None = None
    source_url: str | None = None

    # Award
    amount: str | None = None
    amount_value: int | None = None
    currency: str | None = "INR"
    deadline: str | None = None
    is_recurring: bool = False

    # Education eligibility
    min_education_level: str | None = None
    eligible_education_levels: list[str] = []
    eligible_courses: list[str] = []
    eligible_branches: list[str] = []

    # Score eligibility
    min_percentage: float | None = None
    min_cgpa: float | None = None
    min_twelfth_percentage: float | None = None
    min_tenth_percentage: float | None = None

    # Demographics
    eligible_states: list[str] = []
    eligible_categories: list[str] = []
    eligible_genders: list[str] = []
    eligible_nationality: str | None = None
    for_differently_abled: bool | None = None

    # Financial
    max_annual_income: int | None = None
    min_annual_income: int | None = None

    # Documents & rules
    required_documents: list[str] = []
    additional_rules: str | None = None

    is_demo: bool = True

    # Legacy field — kept so existing code referencing criteria still works
    @property
    def criteria(self) -> dict[str, Any]:
        return {
            "min_percentage": self.min_percentage,
            "min_cgpa": self.min_cgpa,
            "max_annual_income": self.max_annual_income,
            "eligible_categories": self.eligible_categories,
            "eligible_states": self.eligible_states,
            "min_education_level": self.min_education_level,
        }


class ScholarshipSummary(BaseModel):
    """Lighter version used in list views."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    provider: str | None = None
    amount: str | None = None
    deadline: str | None = None
    is_demo: bool = True
    min_percentage: float | None = None
    min_cgpa: float | None = None
    max_annual_income: int | None = None
    eligible_categories: list[str] = []
    eligible_states: list[str] = []
    min_education_level: str | None = None
    eligible_genders: list[str] = []


# ── Eligibility ────────────────────────────────────────────────────────────────

class EligibilityCriterion(BaseModel):
    """A single matched or failed criterion."""
    criterion: str
    detail: str


class MissingField(BaseModel):
    """A profile field that was needed but not provided."""
    field: str
    criterion: str


class EligibilityResult(BaseModel):
    """
    Deterministic eligibility check result for one scholarship.
    No LLM involved — purely rule-based.
    """
    scholarship: ScholarshipRead
    eligible: bool
    match_score: float                      # 0.0 – 1.0
    matched_criteria: list[EligibilityCriterion] = []
    failed_criteria: list[EligibilityCriterion] = []
    missing_information: list[MissingField] = []


# ── Legacy compat ──────────────────────────────────────────────────────────────

class MatchRequest(BaseModel):
    profile_id: str


class MatchResult(BaseModel):
    """Kept for backward-compat with existing frontend code."""
    scholarship: ScholarshipRead
    score: float = 0.0
    explanation: str = ""
