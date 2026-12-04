"""Pydantic schemas for uploaded documents."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    profile_id: str
    name: str
    doc_type: str
    file_path: str
    mime_type: str | None = None
    size_bytes: int | None = None
    created_at: datetime
