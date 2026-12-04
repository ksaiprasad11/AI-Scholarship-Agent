"""Workflow memory inspection endpoints."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.workflow_memory import WorkflowMemoryRead
from app.services.workflow_service import WorkflowService

router = APIRouter(prefix="/workflows", tags=["Workflows"])


def _serialize(m) -> WorkflowMemoryRead:
    return WorkflowMemoryRead(
        id=m.id,
        domain=m.domain,
        scholarship_id=m.scholarship_id,
        version=m.version,
        steps=json.loads(m.steps) if m.steps else None,
        created_at=m.created_at,
        updated_at=m.updated_at,
    )


@router.get("", response_model=list[WorkflowMemoryRead])
async def list_workflows(
    domain: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    svc = WorkflowService(db)
    memories = await svc.list_all(domain=domain)
    return [_serialize(m) for m in memories]


@router.delete("/{memory_id}", status_code=204)
async def delete_workflow(memory_id: str, db: AsyncSession = Depends(get_db)):
    svc = WorkflowService(db)
    result = await svc.list_all()
    ids = {m.id for m in result}
    if memory_id not in ids:
        raise HTTPException(status_code=404, detail="Workflow memory not found")
    await svc.delete(memory_id)
