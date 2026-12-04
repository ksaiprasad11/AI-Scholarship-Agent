"""
Agent Planner — LLM-powered intent parsing and plan construction.

WHAT THE LLM DOES HERE:
  1. Parse the user's natural-language request into a structured intent.
  2. Select which scholarships to focus on (by name/keyword) if mentioned.
  3. Produce a human-readable goal description.

WHAT THE LLM DOES NOT DO:
  - Decide eligibility (that is always done by the deterministic engine).
  - Fabricate scholarship data.
  - Make decisions that require verified facts.

The planner returns an ExecutionPlan with PlanStep objects.  Each step maps
to a tool in tools.py.  The service layer executes them in order.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.agent.state import AgentStatus, ExecutionPlan, PlanStep
from app.llm.provider import LLMProvider, Message

logger = logging.getLogger(__name__)


# ── Structured output schemas for LLM calls ───────────────────────────────────

class ParsedIntent(BaseModel):
    """
    The LLM returns this when parsing the user's natural-language request.
    All fields are optional — the planner fills in defaults where missing.
    """
    intent: str = Field(
        description=(
            "One of: find_scholarships | prepare_application | "
            "check_eligibility | explain_eligibility | general_query"
        )
    )
    goal_description: str = Field(
        description="One sentence describing what the user wants to achieve."
    )
    scholarship_name_hint: str | None = Field(
        None,
        description=(
            "If the user mentioned a specific scholarship name or keyword, "
            "extract it here. Otherwise null."
        ),
    )
    urgency: str | None = Field(
        None,
        description="If the user mentioned a deadline or urgency, note it. Otherwise null.",
    )

    @field_validator("intent")
    @classmethod
    def validate_intent(cls, v: str) -> str:
        allowed = {
            "find_scholarships", "prepare_application",
            "check_eligibility", "explain_eligibility", "general_query",
        }
        if v not in allowed:
            return "general_query"
        return v


_INTENT_SYSTEM = """\
You are an AI assistant helping students find and apply for scholarships.

Parse the student's request and return a JSON object with:
- intent: one of find_scholarships | prepare_application | check_eligibility | explain_eligibility | general_query
- goal_description: one sentence describing the goal
- scholarship_name_hint: extracted scholarship name/keyword if mentioned, otherwise null
- urgency: any deadline or urgency mentioned, otherwise null

Return ONLY the JSON object, no markdown.
"""

_STEP_DESCRIPTIONS = {
    "find_scholarships": [
        ("load_profile",         "Load student profile from database"),
        ("check_eligibility_all","Run eligibility engine for all scholarships"),
    ],
    "check_eligibility": [
        ("load_profile",         "Load student profile from database"),
        ("get_scholarship",      "Load scholarship details"),
        ("check_eligibility",    "Run deterministic eligibility check"),
    ],
    "prepare_application": [
        ("load_profile",             "Load student profile from database"),
        ("list_profile_documents",   "List uploaded supporting documents"),
        ("get_scholarship",          "Load scholarship details"),
        ("check_eligibility",        "Verify eligibility before proceeding"),
        ("mock_open_portal",         "Open scholarship application portal"),
        ("mock_explore_workflow",    "Explore portal and discover application workflow"),
        ("mock_fill_form",           "Pre-fill application form with profile data"),
        ("mock_validate_form",       "Validate filled form"),
        # SAFETY: next step is ALWAYS waiting for human approval
        ("request_human_approval",   "Present filled form to student for review and approval"),
        # submit_after_approval is NOT added here — it requires explicit human trigger
    ],
    "explain_eligibility": [
        ("load_profile",         "Load student profile from database"),
        ("get_scholarship",      "Load scholarship details"),
        ("check_eligibility",    "Run deterministic eligibility check for detailed breakdown"),
    ],
    "general_query": [
        ("load_profile",         "Load student profile from database"),
        ("list_scholarships",    "List available scholarships"),
    ],
}


class Planner:
    """
    Converts a natural-language user request into a structured ExecutionPlan.

    If no LLM API key is configured, falls back to keyword-based intent parsing.
    """

    def __init__(self, llm: LLMProvider | None = None) -> None:
        self._llm = llm

    async def parse_intent(self, user_request: str) -> ParsedIntent:
        """
        Use the LLM to parse the user's request.
        Falls back to keyword matching if no LLM is available.
        """
        if self._llm is None:
            return self._keyword_fallback(user_request)

        try:
            messages = [
                Message(role="system", content=_INTENT_SYSTEM),
                Message(role="user", content=user_request),
            ]
            parsed = await self._llm.complete_structured(messages, ParsedIntent)
            logger.info("LLM parsed intent: %s — %s", parsed.intent, parsed.goal_description)
            return parsed
        except Exception as exc:
            logger.warning("LLM intent parsing failed (%s), using keyword fallback", exc)
            return self._keyword_fallback(user_request)

    def _keyword_fallback(self, user_request: str) -> ParsedIntent:
        """Deterministic keyword-based intent parser (no LLM required)."""
        text = user_request.lower()

        # explain_eligibility checked FIRST — "why am I eligible" should explain, not check
        if any(k in text for k in ("explain", "why", "reason", "because", "how come")):
            intent = "explain_eligibility"
            goal = "Explain scholarship eligibility"
        elif any(k in text for k in ("prepare", "apply", "application", "fill", "submit")):
            intent = "prepare_application"
            goal = "Prepare a scholarship application"
        elif any(k in text for k in ("eligible", "eligibility", "qualify", "qualified", "check")):
            intent = "check_eligibility"
            goal = "Check scholarship eligibility"
        elif any(k in text for k in ("find", "search", "list", "show", "which", "what")):
            intent = "find_scholarships"
            goal = "Find eligible scholarships"
        else:
            intent = "find_scholarships"
            goal = "Find and check scholarships"

        # Look for scholarship name hints
        hint = None
        for keyword in ("central sector", "post-matric", "post matric", "techfuture",
                        "inspire", "maharashtra", "ews", "differently abled"):
            if keyword in text:
                hint = keyword
                break

        return ParsedIntent(
            intent=intent,
            goal_description=goal,
            scholarship_name_hint=hint,
        )

    def build_plan(
        self,
        intent: ParsedIntent,
        profile_id: str,
        scholarship_id: str | None,
    ) -> ExecutionPlan:
        """
        Build an ExecutionPlan from a parsed intent.

        Scholarship_id is required for prepare_application and check_eligibility.
        For find_scholarships, it can be None.
        """
        step_specs = _STEP_DESCRIPTIONS.get(intent.intent, _STEP_DESCRIPTIONS["general_query"])

        steps: list[PlanStep] = []
        for i, (name, description) in enumerate(step_specs):
            steps.append(PlanStep(
                step_id=f"step_{i+1:02d}",
                name=name,
                description=description,
            ))

        context: dict[str, Any] = {
            "profile_id": profile_id,
            "scholarship_id": scholarship_id,
        }
        if intent.scholarship_name_hint:
            context["scholarship_name_hint"] = intent.scholarship_name_hint

        return ExecutionPlan(
            goal=intent.goal_description,
            intent=intent.intent,
            steps=steps,
            context=context,
        )
