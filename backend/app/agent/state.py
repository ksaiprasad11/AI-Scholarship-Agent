"""
Agent state definitions.

AgentState is the single source of truth for what the agent is currently
doing.  It is persisted to the agent_runs table (status + plan columns)
after every transition so the frontend can always read the current state.

State machine:
                        ┌─────────────────────────────────────────────────┐
  CREATED               │                                                 │
    │                   ▼                                                 │
  PLANNING ──► CHECKING_ELIGIBILITY ──► ELIGIBLE                         │
                                            │                            │
                                         PLANNING_APPLICATION            │
                                            │                            │
                                        OPENING_PORTAL                   │
                                            │                            │
                                        EXPLORING_WORKFLOW               │
                                            │                            │
                                        FILLING_FORM                     │
                                            │                            │
                                        VALIDATING                       │
                                            │                            │
                                        WAITING_FOR_APPROVAL  ◄──────────┘
                                            │
                                    (human approves)
                                            │
                                        SUBMITTING
                                            │
                                        COMPLETED
                                            │
                              Any state → FAILED / CANCELLED
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class AgentStatus(str, Enum):
    """All valid status values for an agent run."""
    CREATED = "CREATED"
    PLANNING = "PLANNING"
    CHECKING_ELIGIBILITY = "CHECKING_ELIGIBILITY"
    PLANNING_APPLICATION = "PLANNING_APPLICATION"
    OPENING_PORTAL = "OPENING_PORTAL"
    EXPLORING_WORKFLOW = "EXPLORING_WORKFLOW"
    FILLING_FORM = "FILLING_FORM"
    VALIDATING = "VALIDATING"
    WAITING_FOR_APPROVAL = "WAITING_FOR_APPROVAL"
    SUBMITTING = "SUBMITTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"

    # Legacy aliases used by existing runs router / frontend
    EXPLORING = "EXPLORING"
    FILLING = "FILLING"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    RECOVERING = "RECOVERING"

    @property
    def is_terminal(self) -> bool:
        return self in (
            AgentStatus.COMPLETED,
            AgentStatus.FAILED,
            AgentStatus.CANCELLED,
        )

    @property
    def requires_approval(self) -> bool:
        return self in (AgentStatus.WAITING_FOR_APPROVAL, AgentStatus.AWAITING_APPROVAL)


@dataclass
class PlanStep:
    """A single step in an execution plan."""
    step_id: str
    name: str
    description: str
    # PENDING | RUNNING | SUCCESS | FAILED | SKIPPED
    status: str = "PENDING"
    result: dict[str, Any] | None = None
    error: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "step_id": self.step_id,
            "name": self.name,
            "description": self.description,
            "status": self.status,
            "result": self.result,
            "error": self.error,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


@dataclass
class ExecutionPlan:
    """
    Structured execution plan produced by the planner.

    goal: What the agent is trying to accomplish.
    intent: Parsed intent type (find_scholarships | prepare_application | explain_eligibility)
    steps: Ordered list of steps to execute.
    context: Arbitrary key→value pairs the planner wants to carry forward.
    """
    goal: str
    intent: str
    steps: list[PlanStep] = field(default_factory=list)
    context: dict[str, Any] = field(default_factory=dict)
    current_step_index: int = 0

    @property
    def current_step(self) -> PlanStep | None:
        if 0 <= self.current_step_index < len(self.steps):
            return self.steps[self.current_step_index]
        return None

    @property
    def is_complete(self) -> bool:
        return self.current_step_index >= len(self.steps)

    def advance(self) -> None:
        self.current_step_index += 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "goal": self.goal,
            "intent": self.intent,
            "current_step_index": self.current_step_index,
            "current_step": self.current_step.to_dict() if self.current_step else None,
            "steps": [s.to_dict() for s in self.steps],
            "context": self.context,
        }


@dataclass
class AgentState:
    """
    Complete runtime state for one agent run.

    Kept in memory while the run is active; serialised to JSON and stored
    in AgentRun.plan after every status transition.
    """
    run_id: str
    profile_id: str
    scholarship_id: str | None
    status: AgentStatus
    user_request: str
    plan: ExecutionPlan | None = None
    error: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def touch(self) -> None:
        self.updated_at = datetime.now(timezone.utc)

    def transition(self, new_status: AgentStatus) -> None:
        self.status = new_status
        self.touch()

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "profile_id": self.profile_id,
            "scholarship_id": self.scholarship_id,
            "status": self.status.value,
            "user_request": self.user_request,
            "plan": self.plan.to_dict() if self.plan else None,
            "error": self.error,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }
