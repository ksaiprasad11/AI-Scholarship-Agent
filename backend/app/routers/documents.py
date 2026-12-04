"""Document upload and listing endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, UploadFile, Form
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.document import DocumentRead
from app.services.document_service import DocumentService
from app.services.profile_service import ProfileNotFoundError, ProfileService

router = APIRouter(prefix="/profiles", tags=["Documents"])


@router.post("/{profile_id}/documents", response_model=DocumentRead, status_code=201)
async def upload_document(
    profile_id: str,
    file: UploadFile,
    doc_type: str = Form(default="other"),
    db: AsyncSession = Depends(get_db),
):
    # Verify profile exists
    try:
        await ProfileService(db).get(profile_id)
    except ProfileNotFoundError:
        raise HTTPException(status_code=404, detail="Profile not found")

    svc = DocumentService(db)
    doc = await svc.upload(profile_id, file, doc_type)
    return DocumentRead.model_validate(doc, from_attributes=True)


@router.get("/{profile_id}/documents", response_model=list[DocumentRead])
async def list_documents(profile_id: str, db: AsyncSession = Depends(get_db)):
    try:
        await ProfileService(db).get(profile_id)
    except ProfileNotFoundError:
        raise HTTPException(status_code=404, detail="Profile not found")

    svc = DocumentService(db)
    docs = await svc.list_for_profile(profile_id)
    return [DocumentRead.model_validate(d, from_attributes=True) for d in docs]
