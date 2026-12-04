"""Pydantic schemas for agent runs, steps, and evidence."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class RunStepRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    run_id: str
    step_name: str
    status: str
    detail: Any | None = None   # parsed from JSON string by the service layer
    snapshot: str | None = None
    created_at: datetime


class SubmissionEvidenceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    run_id: str
    confirmation: str | None = None
    screenshot_path: str | None = None
    captured_at: datetime


class AgentRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    profile_id: str
    scholarship_id: str
    status: str
    started_at: datetime
    completed_at: datetime | None = None
    error: str | None = None
    steps: list[RunStepRead] = []
    evidence: list[SubmissionEvidenceRead] = []


class RunCreateRequest(BaseModel):
    profile_id: str
    scholarship_id: str


class RunCreateResponse(BaseModel):
    id: str
    status: str
