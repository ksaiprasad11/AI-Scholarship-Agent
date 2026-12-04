"""Document upload and retrieval service."""

from __future__ import annotations

import os
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.document import Document

_ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "image/png",
    "image/jpeg",
    "image/jpg",
}

_MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


class DocumentService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._uploads_dir = Path(get_settings().uploads_dir)

    async def upload(self, profile_id: str, file: UploadFile, doc_type: str = "other") -> Document:
        # Validate MIME type
        if file.content_type not in _ALLOWED_MIME_TYPES:
            raise HTTPException(
                status_code=415,
                detail=f"Unsupported file type {file.content_type!r}. "
                       f"Allowed: PDF, DOCX, PNG, JPG.",
            )

        # Read and validate size
        content = await file.read()
        if len(content) > _MAX_FILE_SIZE:
            raise HTTPException(
                status_code=413,
                detail="File exceeds the 10 MB limit.",
            )

        # Persist to disk
        dest_dir = self._uploads_dir / profile_id
        dest_dir.mkdir(parents=True, exist_ok=True)
        doc_id = str(uuid.uuid4())
        suffix = Path(file.filename or "file").suffix
        file_path = dest_dir / f"{doc_id}{suffix}"
        file_path.write_bytes(content)

        # Store metadata in DB
        doc = Document(
            id=doc_id,
            profile_id=profile_id,
            name=file.filename or f"document{suffix}",
            doc_type=doc_type,
            file_path=str(file_path.relative_to(self._uploads_dir)),
            mime_type=file.content_type,
            size_bytes=len(content),
        )
        self._db.add(doc)
        await self._db.flush()
        return doc

    async def list_for_profile(self, profile_id: str) -> list[Document]:
        result = await self._db.execute(
            select(Document)
            .where(Document.profile_id == profile_id)
            .order_by(Document.created_at.desc())
        )
        return list(result.scalars().all())
