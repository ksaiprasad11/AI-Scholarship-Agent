"""
Recovery Agent — detects workflow failures, classifies them, and attempts
to rediscover semantically equivalent actions.

Recovery flow:
    execute()
        ↓
    step fails
        ↓
    classify_failure() → FailureKind
        ↓
    TRANSIENT? → retry (up to MAX_RECOVERY_ATTEMPTS)
    AUTH/CAPTCHA? → escalate immediately (never bypass)
    OTHER? → rediscover()
        ↓
    rediscover() → RecoveryCandidate | None
        ↓
    confidence ≥ AUTO_APPLY_THRESHOLD? → apply, bump version
    confidence ≥ MIN_ATTEMPT_THRESHOLD? → attempt, log outcome
    confidence < MIN_ATTEMPT_THRESHOLD? → escalate to human

The LLM is used ONLY for:
  1. Classifying the failure from the page snapshot.
  2. Proposing a replacement step from available page elements.

All eligibility decisions and step execution remain deterministic.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from app.agent.recovery_types import (
    AUTO_APPLY_THRESHOLD,
    MAX_RECOVERY_ATTEMPTS,
    MIN_ATTEMPT_THRESHOLD,
    AuthRequiredError,
    CaptchaDetectedError,
    FailedStep,
    FailureKind,
    RecoveryCandidate,
    RecoveryEvent,
    RecoveryFailedError,
)

logger = logging.getLogger(__name__)


# ── LLM prompt templates ──────────────────────────────────────────────────────

_CLASSIFY_SYSTEM = """You are a browser automation failure analyst.

Given a failed workflow step and the current page snapshot, classify the failure.

Return a JSON object:
{
  "failure_kind": "element_not_found | text_changed | page_changed | navigation_error | transient_error | auth_required | captcha | unknown",
  "confidence": 0.0-1.0,
  "reasoning": "one sentence"
}

Rules:
- "auth_required" if a login form appeared.
- "captcha" if any CAPTCHA widget is visible.
- "text_changed" if the button/link text has changed but the action is still present.
- "element_not_found" if the element no longer exists.
- "transient_error" for network timeouts, 5xx responses, or temporary loading states.
- "page_changed" for significant structural changes.
Return ONLY the JSON object."""


_REDISCOVER_SYSTEM = """You are a browser automation recovery expert.

A workflow step failed and you must propose a replacement based on the CURRENT page state.

Rules:
1. Only propose actions visible on the current page.
2. DO NOT guess or invent elements that are not in the snapshot.
3. If you cannot find a semantically equivalent action, return confidence < 0.5.
4. Never suggest bypassing authentication, CAPTCHA, or security controls.

Return a JSON object:
{
  "step_type": "navigate | click | fill | select | upload | wait | verify",
  "selector_hint": "describe the element clearly (text, aria-label, CSS selector hint)",
  "description": "what this step does",
  "confidence": 0.0-1.0,
  "reasoning": "why this replacement is appropriate"
}

If no equivalent exists, return:
{"confidence": 0.0, "reasoning": "No equivalent action found on current page"}"""


class RecoveryAgent:
    """
    Handles workflow step failures by:
      1. Classifying the failure kind deterministically where possible.
      2. Using the LLM to propose a replacement from the live page state.
      3. Applying the replacement if confidence is sufficient.
      4. Escalating to the human if not.

    Always uses mock mode when no LLM is configured (safe for testing).
    """

    def __init__(self, llm=None) -> None:
        self._llm = llm

    # ── Public entry point ────────────────────────────────────────────────────

    async def recover(
        self,
        run_id: str,
        memory_id: str,
        failed_step: FailedStep,
        workflow_service,               # WorkflowService instance
        attempt: int = 1,
    ) -> tuple[RecoveryCandidate, RecoveryEvent]:
        """
        Attempt to recover from a failed workflow step.

        Returns (RecoveryCandidate, RecoveryEvent) on success.
        Raises RecoveryFailedError if recovery is impossible or not confident enough.
        Raises AuthRequiredError / CaptchaDetectedError for security blocks.
        """
        logger.info(
            "Recovery attempt %d/%d for step %r (run=%s)",
            attempt, MAX_RECOVERY_ATTEMPTS, failed_step.step_id, run_id,
        )

        # ── 1. Hard-stop on security blocks ───────────────────────────────────
        if failed_step.failure_kind == FailureKind.AUTH_REQUIRED:
            event = RecoveryEvent.create(
                run_id=run_id, memory_id=memory_id,
                failed_step=failed_step, candidate=None,
                outcome="ESCALATED",
                notes="Authentication required — pausing for user interaction",
            )
            raise AuthRequiredError(
                "The page requires authentication. Please sign in and then resume."
            )

        if failed_step.failure_kind == FailureKind.CAPTCHA:
            event = RecoveryEvent.create(
                run_id=run_id, memory_id=memory_id,
                failed_step=failed_step, candidate=None,
                outcome="ESCALATED",
                notes="CAPTCHA detected — cannot proceed without user",
            )
            raise CaptchaDetectedError(
                "A CAPTCHA was detected. Please solve it and then resume."
            )

        # ── 2. Transient errors get retried (up to max) ───────────────────────
        if failed_step.failure_kind == FailureKind.TRANSIENT_ERROR:
            if attempt < MAX_RECOVERY_ATTEMPTS:
                logger.info("Transient error — will retry (attempt %d)", attempt)
                candidate = RecoveryCandidate(
                    step_id=failed_step.step_id,
                    step_type=failed_step.step_type,
                    selector_hint=failed_step.selector_hint,
                    description=f"[RETRY] {failed_step.description}",
                    confidence=0.90,
                    reasoning="Transient error — retrying the same step",
                )
                event = RecoveryEvent.create(
                    run_id=run_id, memory_id=memory_id,
                    failed_step=failed_step, candidate=candidate,
                    outcome="SUCCESS", notes="Retry scheduled",
                )
                return candidate, event
            # Max retries exhausted
            self._raise_failed(run_id, memory_id, failed_step, "Max retry attempts exhausted")

        # ── 3. Use LLM (or mock) to rediscover ───────────────────────────────
        candidate = await self._rediscover(failed_step)

        if candidate is None or candidate.confidence < MIN_ATTEMPT_THRESHOLD:
            event = RecoveryEvent.create(
                run_id=run_id, memory_id=memory_id,
                failed_step=failed_step,
                candidate=candidate,
                outcome="ESCALATED",
                notes=f"Confidence too low ({candidate.confidence if candidate else 0:.2f} < {MIN_ATTEMPT_THRESHOLD}) — escalating to human",
            )
            await self._append_recovery_event(workflow_service, memory_id, event)
            raise RecoveryFailedError(
                f"Cannot confidently recover step '{failed_step.description}'. "
                f"Human review required.",
                escalate_to_human=True,
            )

        # ── 4. High-confidence: auto-apply and version the workflow ───────────
        if candidate.confidence >= AUTO_APPLY_THRESHOLD:
            new_memory = await workflow_service.create_version(
                memory_id=memory_id,
                step_id=failed_step.step_id,
                new_step={
                    "step_id": candidate.step_id,
                    "type": candidate.step_type,
                    "selector_hint": candidate.selector_hint,
                    "description": candidate.description,
                    "value": None,
                    "field_key": None,
                },
                reason=f"Auto-recovered: '{failed_step.description}' → '{candidate.description}' (confidence {candidate.confidence:.0%})",
            )
            event = RecoveryEvent.create(
                run_id=run_id, memory_id=new_memory.id,
                failed_step=failed_step, candidate=candidate,
                outcome="SUCCESS", new_version=new_memory.version,
                notes=f"Auto-applied (confidence {candidate.confidence:.0%})",
            )
            await self._append_recovery_event(workflow_service, new_memory.id, event)
            logger.info(
                "Step recovered: '%s' → '%s' (%.0f%% confidence, v%d)",
                failed_step.selector_hint, candidate.selector_hint,
                candidate.confidence * 100, new_memory.version,
            )
            return candidate, event

        # ── 5. Medium-confidence: attempt but do NOT auto-version ─────────────
        logger.warning(
            "Medium-confidence recovery (%.0f%%) — attempting but not versioning",
            candidate.confidence * 100,
        )
        event = RecoveryEvent.create(
            run_id=run_id, memory_id=memory_id,
            failed_step=failed_step, candidate=candidate,
            outcome="SUCCESS",
            notes=f"Medium-confidence attempt ({candidate.confidence:.0%}) — not versioning",
        )
        await self._append_recovery_event(workflow_service, memory_id, event)
        return candidate, event

    # ── Failure classification ─────────────────────────────────────────────────

    async def classify_failure(
        self, failed_step: FailedStep, page_snapshot: dict[str, Any]
    ) -> FailureKind:
        """
        Classify why a step failed.  Uses deterministic checks first, then
        falls back to the LLM if needed.
        """
        error = (failed_step.error_message or "").lower()
        snapshot_text = json.dumps(page_snapshot).lower()

        # ── Deterministic checks ──────────────────────────────────────────────
        if any(k in error for k in ("captcha", "recaptcha", "hcaptcha")):
            return FailureKind.CAPTCHA
        if any(k in snapshot_text for k in ("captcha", "recaptcha", "hcaptcha")):
            return FailureKind.CAPTCHA

        if any(k in error for k in ("login", "sign in", "sign-in", "authenticate", "unauthorized", "401")):
            return FailureKind.AUTH_REQUIRED
        if any(k in snapshot_text for k in ("log in to continue", "please sign in", "login required")):
            return FailureKind.AUTH_REQUIRED

        if any(k in error for k in ("timeout", "timed out", "network", "connection", "503", "502", "504", "500")):
            return FailureKind.TRANSIENT_ERROR

        if any(k in error for k in ("not found", "no element", "element not found", "locator")):
            return FailureKind.ELEMENT_NOT_FOUND

        if any(k in error for k in ("navigation", "redirect", "url")):
            return FailureKind.NAVIGATION_ERROR

        # ── LLM classification (optional) ─────────────────────────────────────
        if self._llm is not None:
            try:
                from app.llm.provider import Message
                from pydantic import BaseModel

                class _Classification(BaseModel):
                    failure_kind: str = "unknown"
                    confidence: float = 0.5
                    reasoning: str = ""

                messages = [
                    Message(role="system", content=_CLASSIFY_SYSTEM),
                    Message(
                        role="user",
                        content=f"Failed step: {json.dumps(failed_step.to_dict())}\n\nPage snapshot: {json.dumps(page_snapshot)[:2000]}",
                    ),
                ]
                result = await self._llm.complete_structured(messages, _Classification)
                try:
                    return FailureKind(result.failure_kind)
                except ValueError:
                    pass
            except Exception as exc:
                logger.warning("LLM classification failed: %s", exc)

        return FailureKind.UNKNOWN

    # ── Rediscovery ────────────────────────────────────────────────────────────

    async def _rediscover(self, failed_step: FailedStep) -> RecoveryCandidate | None:
        """
        Propose a replacement step for the failed one.
        Uses LLM if available, otherwise uses the mock rediscovery.
        """
        if self._llm is not None:
            return await self._llm_rediscover(failed_step)
        return self._mock_rediscover(failed_step)

    async def _llm_rediscover(self, failed_step: FailedStep) -> RecoveryCandidate | None:
        """LLM-based rediscovery — uses actual page snapshot to find alternative."""
        try:
            from app.llm.provider import Message
            from pydantic import BaseModel

            class _Candidate(BaseModel):
                step_type: str = "click"
                selector_hint: str = ""
                description: str = ""
                confidence: float = 0.0
                reasoning: str = ""

            messages = [
                Message(role="system", content=_REDISCOVER_SYSTEM),
                Message(
                    role="user",
                    content=(
                        f"Failed step:\n{json.dumps(failed_step.to_dict(), indent=2)}\n\n"
                        f"Current page snapshot:\n{json.dumps(failed_step.page_snapshot)[:3000]}"
                    ),
                ),
            ]
            result = await self._llm.complete_structured(messages, _Candidate)

            if not result.selector_hint:
                return None

            return RecoveryCandidate(
                step_id=failed_step.step_id,
                step_type=result.step_type,
                selector_hint=result.selector_hint,
                description=result.description,
                confidence=max(0.0, min(1.0, result.confidence)),
                reasoning=result.reasoning,
            )
        except Exception as exc:
            logger.warning("LLM rediscovery failed: %s", exc)
            return self._mock_rediscover(failed_step)

    def _mock_rediscover(self, failed_step: FailedStep) -> RecoveryCandidate | None:
        """
        Mock rediscovery for testing without a real browser or LLM.

        Applies deterministic text-change recovery patterns so tests can
        verify recovery logic end-to-end without external dependencies.
        """
        hint = (failed_step.selector_hint or "").lower()
        desc = (failed_step.description or "").lower()

        # Known button-text change patterns (old → new)
        TEXT_CHANGE_MAP = {
            "apply now":         ("start application",  0.92, "Button text changed from 'Apply Now' to 'Start Application'"),
            "apply":             ("apply now",           0.88, "Button text changed: 'Apply' → 'Apply Now'"),
            "start application": ("begin application",   0.90, "Button text changed: 'Start Application' → 'Begin Application'"),
            "submit":            ("submit application",  0.85, "Submit button text changed"),
            "next":              ("continue",            0.87, "Navigation button text changed: 'Next' → 'Continue'"),
            "login":             ("sign in",             0.93, "Auth button text changed: 'Login' → 'Sign In'"),
            "register":          ("create account",      0.88, "Registration button text changed"),
            "upload":            ("attach file",         0.85, "Upload button text changed"),
        }

        for old_text, (new_text, conf, reason) in TEXT_CHANGE_MAP.items():
            if old_text in hint or old_text in desc:
                return RecoveryCandidate(
                    step_id=failed_step.step_id,
                    step_type=failed_step.step_type,
                    selector_hint=new_text,
                    description=f"{failed_step.description} (recovered: text changed to '{new_text}')",
                    confidence=conf,
                    reasoning=reason,
                )

        # Generic element-not-found with medium confidence
        if failed_step.failure_kind == FailureKind.ELEMENT_NOT_FOUND:
            return RecoveryCandidate(
                step_id=failed_step.step_id,
                step_type=failed_step.step_type,
                selector_hint=f"[aria-label*='{hint[:20]}'], [placeholder*='{hint[:20]}']",
                description=f"[RECOVERED] {failed_step.description}",
                confidence=0.55,
                reasoning="Generic attribute-based fallback selector",
            )

        # Unknown failure — cannot recover
        return RecoveryCandidate(
            step_id=failed_step.step_id,
            step_type=failed_step.step_type,
            selector_hint="",
            description="",
            confidence=0.0,
            reasoning="No recovery pattern available for this failure kind",
        )

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _raise_failed(
        self,
        run_id: str,
        memory_id: str,
        failed_step: FailedStep,
        reason: str,
    ) -> None:
        logger.error("Recovery failed for step %r: %s", failed_step.step_id, reason)
        raise RecoveryFailedError(reason, escalate_to_human=True)

    async def _append_recovery_event(
        self,
        workflow_service,
        memory_id: str,
        event: RecoveryEvent,
    ) -> None:
        """Append a recovery event to the workflow memory record."""
        try:
            await workflow_service.append_recovery_event(memory_id, event.to_dict())
        except Exception as exc:
            logger.warning("Could not persist recovery event: %s", exc)
