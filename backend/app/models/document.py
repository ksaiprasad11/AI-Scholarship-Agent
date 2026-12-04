"""Uploaded document ORM model."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> str:
    return str(uuid.uuid4())


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    profile_id: Mapped[str] = mapped_column(
        String, ForeignKey("profiles.id", ondelete="CASCADE"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    name: Mapped[str] = mapped_column(String(255))
    # transcript | recommendation | essay | other
    doc_type: Mapped[str] = mapped_column(String(50), default="other")
    file_path: Mapped[str] = mapped_column(String(1024))   # relative path under uploads/
    mime_type: Mapped[str | None] = mapped_column(String(100))
    size_bytes: Mapped[int | None] = mapped_column()

    # Relationship back to profile
    profile: Mapped["Profile"] = relationship("Profile", back_populates="documents")  # noqa: F821

    def __repr__(self) -> str:
        return f"<Document id={self.id!r} name={self.name!r}>"
