"""
Shared types for the workflow recovery system.

Kept separate from recovery_agent.py so tests and the workflow service
can import them without pulling in agent dependencies.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


# ── Failure classification ────────────────────────────────────────────────────

class FailureKind(str, Enum):
    """Why a workflow step failed."""
    ELEMENT_NOT_FOUND = "element_not_found"     # selector matched nothing
    TEXT_CHANGED      = "text_changed"           # button/label text changed
    PAGE_CHANGED      = "page_changed"           # page structure changed significantly
    NAVIGATION_ERROR  = "navigation_error"       # wrong URL / redirect
    TRANSIENT_ERROR   = "transient_error"        # network timeout, 5xx, etc.
    AUTH_REQUIRED     = "auth_required"          # login wall appeared
    CAPTCHA           = "captcha"                # CAPTCHA detected — must not bypass
    UNKNOWN           = "unknown"                # cannot classify


# ── Confidence thresholds ─────────────────────────────────────────────────────

# Minimum confidence to auto-apply a recovered step without asking the user.
AUTO_APPLY_THRESHOLD   = 0.80

# Minimum confidence to attempt execution (below this → escalate to human).
MIN_ATTEMPT_THRESHOLD  = 0.50

# Maximum number of recovery attempts before escalating.
MAX_RECOVERY_ATTEMPTS  = 3


# ── Data classes ──────────────────────────────────────────────────────────────

@dataclass
class FailedStep:
    """Represents a workflow step that did not execute successfully."""
    step_id: str
    step_type: str          # navigate | click | fill | select | upload | wait | verify
    selector_hint: str
    description: str
    failure_kind: FailureKind
    error_message: str
    page_snapshot: dict[str, Any] = field(default_factory=dict)
    attempt_number: int = 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "step_id": self.step_id,
            "step_type": self.step_type,
            "selector_hint": self.selector_hint,
            "description": self.description,
            "failure_kind": self.failure_kind.value,
            "error_message": self.error_message,
            "attempt_number": self.attempt_number,
        }


@dataclass
class RecoveryCandidate:
    """A proposed replacement for a failed step."""
    step_id: str
    step_type: str
    selector_hint: str
    description: str
    confidence: float       # 0.0–1.0
    reasoning: str          # why this replacement was chosen

    def to_dict(self) -> dict[str, Any]:
        return {
            "step_id": self.step_id,
            "step_type": self.step_type,
            "selector_hint": self.selector_hint,
            "description": self.description,
            "confidence": round(self.confidence, 3),
            "reasoning": self.reasoning,
        }


@dataclass
class RecoveryEvent:
    """Logged whenever recovery is attempted."""
    event_id: str
    run_id: str
    memory_id: str
    timestamp: str
    failed_step: dict[str, Any]
    candidate: dict[str, Any] | None
    outcome: str            # SUCCESS | FAILED | ESCALATED | SKIPPED
    new_version: int | None = None
    notes: str = ""

    @classmethod
    def create(
        cls,
        run_id: str,
        memory_id: str,
        failed_step: FailedStep,
        candidate: RecoveryCandidate | None,
        outcome: str,
        new_version: int | None = None,
        notes: str = "",
    ) -> "RecoveryEvent":
        return cls(
            event_id=f"rec-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}",
            run_id=run_id,
            memory_id=memory_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            failed_step=failed_step.to_dict(),
            candidate=candidate.to_dict() if candidate else None,
            outcome=outcome,
            new_version=new_version,
            notes=notes,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "run_id": self.run_id,
            "memory_id": self.memory_id,
            "timestamp": self.timestamp,
            "failed_step": self.failed_step,
            "candidate": self.candidate,
            "outcome": self.outcome,
            "new_version": self.new_version,
            "notes": self.notes,
        }


class RecoveryFailedError(Exception):
    """Raised when recovery exhausts all attempts or confidence is too low."""
    def __init__(self, message: str, escalate_to_human: bool = False) -> None:
        super().__init__(message)
        self.escalate_to_human = escalate_to_human


class AuthRequiredError(Exception):
    """Raised when the page requires authentication — must pause for the user."""
    pass


class CaptchaDetectedError(Exception):
    """Raised when a CAPTCHA is detected — must NOT attempt to bypass."""
    pass
