"""Pydantic schemas for workflow memories."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class WorkflowStep(BaseModel):
    step_id: str
    type: str   # navigate | click | fill | select | upload | wait | verify
    selector_hint: str | None = None
    value: str | None = None
    field_key: str | None = None
    description: str = ""


class WorkflowMemoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    domain: str
    scholarship_id: str | None = None
    version: int
    steps: list[Any] | None = None  # parsed from JSON; could be list[WorkflowStep]
    created_at: datetime
    updated_at: datetime


class WorkflowMemoryList(BaseModel):
    items: list[WorkflowMemoryRead]
    total: int
