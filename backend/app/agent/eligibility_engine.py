"""
Deterministic Eligibility Engine.

Evaluates a StudentProfile against a Scholarship using only hard rules —
no LLM calls.  The LLM is reserved for generating human-readable explanations
of why a student matched or didn't match; it is NOT used to decide eligibility.

Output shape:
    {
        "eligible": bool,
        "match_score": float,       # 0.0 – 1.0
        "matched_criteria": [...],  # rules that passed
        "failed_criteria": [...],   # rules that failed
        "missing_information": [...] # profile fields needed but not provided
    }

Scoring:
    - Each criterion is weighted.
    - match_score = sum(weights of passed criteria) / sum(all applicable weights)
    - Criteria with no data in profile are excluded from the denominator
      (they are reported in missing_information, not in failed).
    - A scholarship is eligible only when ALL hard-fail criteria pass.
      Missing information never causes a hard fail — the student could
      still be eligible once they fill their profile.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class EligibilityResult:
    eligible: bool
    match_score: float
    matched_criteria: list[dict[str, Any]] = field(default_factory=list)
    failed_criteria: list[dict[str, Any]] = field(default_factory=list)
    missing_information: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "eligible": self.eligible,
            "match_score": round(self.match_score, 3),
            "matched_criteria": self.matched_criteria,
            "failed_criteria": self.failed_criteria,
            "missing_information": self.missing_information,
        }


def _parse_json_list(value: str | list | None) -> list[str]:
    """
    Coerce a value to a list[str].

    Accepts:
      - None or empty string  → []
      - Python list already   → returned as-is (cast items to str)
      - JSON-encoded string   → parsed then cast
    """
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v) for v in value]
    if not value:
        return []
    try:
        result = json.loads(value)
        return [str(v) for v in result] if isinstance(result, list) else []
    except (json.JSONDecodeError, TypeError):
        return []


# ── Education level ordering ──────────────────────────────────────────────────

_EDUCATION_ORDER = {
    "10th": 0,
    "12th": 1,
    "diploma": 2,
    "ug": 3,
    "pg": 4,
    "phd": 5,
    "other": 3,   # treat "other" as UG level
}


def _education_level_gte(profile_level: str, required_level: str) -> bool:
    """Return True if profile_level meets or exceeds required_level."""
    return _EDUCATION_ORDER.get(profile_level, -1) >= _EDUCATION_ORDER.get(required_level, 0)


# ── Core evaluator ────────────────────────────────────────────────────────────

def evaluate(profile_data: dict[str, Any], scholarship_data: dict[str, Any]) -> EligibilityResult:
    """
    Evaluate a student profile against a scholarship.

    Both arguments are plain dicts (ORM objects serialized via __dict__ or
    model_dump).  This keeps the engine independent of SQLAlchemy models.
    """
    matched: list[dict] = []
    failed: list[dict] = []
    missing: list[dict] = []

    # Criteria weights — higher = more important for the score
    # Hard-fail criteria are marked; a single hard-fail → eligible=False
    WEIGHT_HARD = 10.0
    WEIGHT_MEDIUM = 5.0
    WEIGHT_SOFT = 2.0

    weighted_pass = 0.0
    weighted_total = 0.0

    def _pass(label: str, detail: str, weight: float) -> None:
        nonlocal weighted_pass, weighted_total
        matched.append({"criterion": label, "detail": detail})
        weighted_pass += weight
        weighted_total += weight

    def _fail(label: str, detail: str, weight: float) -> None:
        nonlocal weighted_total
        failed.append({"criterion": label, "detail": detail})
        weighted_total += weight

    def _missing(field_name: str, label: str, weight: float) -> None:
        """Profile lacks data needed to evaluate this criterion."""
        missing.append({"field": field_name, "criterion": label})
        # Missing is excluded from both numerator and denominator

    # ── 1. Education level ────────────────────────────────────────────────────
    min_edu = scholarship_data.get("min_education_level")
    if min_edu:
        p_edu = profile_data.get("education_level")
        if not p_edu:
            _missing("education_level", f"Minimum education level: {min_edu}", WEIGHT_HARD)
        elif _education_level_gte(p_edu, min_edu):
            _pass("Education level", f"{p_edu} meets minimum {min_edu}", WEIGHT_HARD)
        else:
            _fail("Education level", f"{p_edu} is below required {min_edu}", WEIGHT_HARD)

    # ── 2. Eligible education levels (exact list) ─────────────────────────────
    eligible_edu_levels = _parse_json_list(scholarship_data.get("eligible_education_levels"))
    if eligible_edu_levels:
        p_edu = profile_data.get("education_level")
        if not p_edu:
            _missing("education_level", f"Must be one of: {', '.join(eligible_edu_levels)}", WEIGHT_HARD)
        elif p_edu in eligible_edu_levels:
            _pass("Education level (eligible list)", f"{p_edu} is in allowed levels", WEIGHT_HARD)
        else:
            _fail("Education level (eligible list)", f"{p_edu} not in {', '.join(eligible_edu_levels)}", WEIGHT_HARD)

    # ── 3. Eligible courses ───────────────────────────────────────────────────
    eligible_courses = _parse_json_list(scholarship_data.get("eligible_courses"))
    if eligible_courses:
        p_course = (profile_data.get("course") or "").strip()
        if not p_course:
            _missing("course", f"Course must be one of: {', '.join(eligible_courses)}", WEIGHT_MEDIUM)
        else:
            # Case-insensitive partial match
            course_match = any(
                ec.lower() in p_course.lower() or p_course.lower() in ec.lower()
                for ec in eligible_courses
            )
            if course_match:
                _pass("Course", f"{p_course} matches eligible courses", WEIGHT_MEDIUM)
            else:
                _fail("Course", f"{p_course} not in eligible courses: {', '.join(eligible_courses)}", WEIGHT_MEDIUM)

    # ── 4. Eligible branches ──────────────────────────────────────────────────
    eligible_branches = _parse_json_list(scholarship_data.get("eligible_branches"))
    if eligible_branches:
        p_branch = (profile_data.get("branch") or "").strip()
        if not p_branch:
            _missing("branch", f"Branch must be one of: {', '.join(eligible_branches)}", WEIGHT_SOFT)
        else:
            branch_match = any(
                eb.lower() in p_branch.lower() or p_branch.lower() in eb.lower()
                for eb in eligible_branches
            )
            if branch_match:
                _pass("Branch", f"{p_branch} matches eligible branches", WEIGHT_SOFT)
            else:
                _fail("Branch", f"{p_branch} not in eligible branches: {', '.join(eligible_branches)}", WEIGHT_SOFT)

    # ── 5. Minimum percentage ─────────────────────────────────────────────────
    min_pct = scholarship_data.get("min_percentage")
    if min_pct is not None:
        p_pct = profile_data.get("percentage")
        p_cgpa = profile_data.get("cgpa")

        if p_pct is not None:
            if p_pct >= min_pct:
                _pass("Percentage", f"{p_pct}% ≥ {min_pct}% required", WEIGHT_HARD)
            else:
                _fail("Percentage", f"{p_pct}% is below {min_pct}% required", WEIGHT_HARD)
        elif p_cgpa is not None:
            # Convert CGPA (0-10) to percentage: cgpa * 9.5 is a common approximation
            equiv_pct = p_cgpa * 9.5
            if equiv_pct >= min_pct:
                _pass("Percentage (CGPA converted)", f"CGPA {p_cgpa} → ~{equiv_pct:.1f}% ≥ {min_pct}% required", WEIGHT_HARD)
            else:
                _fail("Percentage (CGPA converted)", f"CGPA {p_cgpa} → ~{equiv_pct:.1f}% < {min_pct}% required", WEIGHT_HARD)
        else:
            _missing("percentage", f"Minimum percentage required: {min_pct}%", WEIGHT_HARD)

    # ── 6. Minimum CGPA ───────────────────────────────────────────────────────
    min_cgpa = scholarship_data.get("min_cgpa")
    if min_cgpa is not None:
        p_cgpa = profile_data.get("cgpa")
        p_pct = profile_data.get("percentage")

        if p_cgpa is not None:
            if p_cgpa >= min_cgpa:
                _pass("CGPA", f"CGPA {p_cgpa} ≥ {min_cgpa} required", WEIGHT_HARD)
            else:
                _fail("CGPA", f"CGPA {p_cgpa} < {min_cgpa} required", WEIGHT_HARD)
        elif p_pct is not None:
            # Convert percentage to CGPA: pct / 9.5
            equiv_cgpa = p_pct / 9.5
            if equiv_cgpa >= min_cgpa:
                _pass("CGPA (percentage converted)", f"{p_pct}% → ~CGPA {equiv_cgpa:.1f} ≥ {min_cgpa} required", WEIGHT_HARD)
            else:
                _fail("CGPA (percentage converted)", f"{p_pct}% → ~CGPA {equiv_cgpa:.1f} < {min_cgpa} required", WEIGHT_HARD)
        else:
            _missing("cgpa", f"Minimum CGPA required: {min_cgpa}", WEIGHT_HARD)

    # ── 7. Minimum 12th percentage ────────────────────────────────────────────
    min_12th = scholarship_data.get("min_twelfth_percentage")
    if min_12th is not None:
        p_12th = profile_data.get("twelfth_percentage")
        if p_12th is None:
            _missing("twelfth_percentage", f"12th percentage must be ≥ {min_12th}%", WEIGHT_MEDIUM)
        elif p_12th >= min_12th:
            _pass("12th percentage", f"{p_12th}% ≥ {min_12th}% required", WEIGHT_MEDIUM)
        else:
            _fail("12th percentage", f"{p_12th}% < {min_12th}% required", WEIGHT_MEDIUM)

    # ── 8. Maximum annual family income ───────────────────────────────────────
    max_income = scholarship_data.get("max_annual_income")
    if max_income is not None:
        p_income = profile_data.get("annual_income")
        if p_income is None:
            _missing("annual_income", f"Annual family income must be ≤ ₹{max_income:,}", WEIGHT_MEDIUM)
        elif p_income <= max_income:
            _pass("Annual income", f"₹{p_income:,} ≤ ₹{max_income:,} limit", WEIGHT_MEDIUM)
        else:
            _fail("Annual income", f"₹{p_income:,} exceeds ₹{max_income:,} limit", WEIGHT_MEDIUM)

    # ── 9. Eligible states ────────────────────────────────────────────────────
    eligible_states = _parse_json_list(scholarship_data.get("eligible_states"))
    if eligible_states:
        p_state = profile_data.get("state") or profile_data.get("domicile_state")
        if not p_state:
            _missing("state", f"Must be from: {', '.join(eligible_states)}", WEIGHT_HARD)
        elif p_state in eligible_states:
            _pass("State", f"{p_state} is in eligible states", WEIGHT_HARD)
        else:
            _fail("State", f"{p_state} not in eligible states: {', '.join(eligible_states)}", WEIGHT_HARD)

    # ── 10. Eligible categories ───────────────────────────────────────────────
    eligible_cats = _parse_json_list(scholarship_data.get("eligible_categories"))
    if eligible_cats:
        p_cat = profile_data.get("category")
        if not p_cat:
            _missing("category", f"Category must be one of: {', '.join(eligible_cats)}", WEIGHT_HARD)
        elif p_cat in eligible_cats:
            _pass("Category", f"{p_cat} is eligible", WEIGHT_HARD)
        else:
            _fail("Category", f"{p_cat} not in eligible categories: {', '.join(eligible_cats)}", WEIGHT_HARD)

    # ── 11. Eligible genders ──────────────────────────────────────────────────
    eligible_genders = _parse_json_list(scholarship_data.get("eligible_genders"))
    if eligible_genders:
        p_gender = profile_data.get("gender")
        if not p_gender:
            _missing("gender", f"Gender must be one of: {', '.join(eligible_genders)}", WEIGHT_SOFT)
        elif p_gender in eligible_genders:
            _pass("Gender", f"{p_gender} is eligible", WEIGHT_SOFT)
        else:
            _fail("Gender", f"{p_gender} not eligible (requires {', '.join(eligible_genders)})", WEIGHT_SOFT)

    # ── 12. Nationality ───────────────────────────────────────────────────────
    req_nationality = scholarship_data.get("eligible_nationality")
    if req_nationality:
        p_nat = (profile_data.get("nationality") or "").strip().lower()
        if not p_nat:
            _missing("nationality", f"Nationality must be {req_nationality}", WEIGHT_MEDIUM)
        elif p_nat == req_nationality.lower() or "indian" in p_nat:
            _pass("Nationality", f"Nationality requirement met", WEIGHT_MEDIUM)
        else:
            _fail("Nationality", f"Nationality {p_nat!r} does not match required {req_nationality}", WEIGHT_MEDIUM)

    # ── 13. Differently-abled specific ───────────────────────────────────────
    for_da = scholarship_data.get("for_differently_abled")
    if for_da is True:
        p_da = profile_data.get("is_differently_abled")
        if p_da is None:
            _missing("is_differently_abled", "Scholarship is for differently-abled students", WEIGHT_HARD)
        elif p_da:
            _pass("Differently-abled", "Student qualifies as differently-abled", WEIGHT_HARD)
        else:
            _fail("Differently-abled", "Scholarship is specifically for differently-abled students", WEIGHT_HARD)

    # ── Score calculation ─────────────────────────────────────────────────────
    score = (weighted_pass / weighted_total) if weighted_total > 0 else 1.0
    # eligible = no hard fails (anything in failed = not eligible)
    eligible = len(failed) == 0

    return EligibilityResult(
        eligible=eligible,
        match_score=score,
        matched_criteria=matched,
        failed_criteria=failed,
        missing_information=missing,
    )
