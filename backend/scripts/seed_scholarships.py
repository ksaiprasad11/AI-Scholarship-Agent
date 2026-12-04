"""
Seed scholarship data into the database.

Usage:
    cd backend
    python scripts/seed_scholarships.py

Run this once after `init_db()` has created the tables.
Idempotent — clears existing scholarships and reinserts all seed records.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

# Allow importing from the app package
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import delete, select

from app.database import AsyncSessionLocal, init_db
from app.models.scholarship import Scholarship


async def seed() -> None:
    seed_path = Path(__file__).parent.parent / "data" / "scholarships_seed.json"
    records = json.loads(seed_path.read_text(encoding="utf-8"))

    await init_db()

    async with AsyncSessionLocal() as session:
        # Delete existing seed rows
        await session.execute(delete(Scholarship))

        for rec in records:
            scholarship = Scholarship(
                name=rec["name"],
                provider=rec.get("provider"),
                description=rec.get("description"),
                website_url=rec.get("website_url"),
                application_url=rec.get("application_url"),
                source_url=rec.get("source_url"),
                amount=rec.get("amount"),
                amount_value=rec.get("amount_value"),
                currency=rec.get("currency", "INR"),
                deadline=rec.get("deadline"),
                is_recurring=rec.get("is_recurring", False),
                # Education
                min_education_level=rec.get("min_education_level"),
                eligible_education_levels=json.dumps(rec.get("eligible_education_levels") or []),
                eligible_courses=json.dumps(rec.get("eligible_courses") or []),
                eligible_branches=json.dumps(rec.get("eligible_branches") or []),
                # Scores
                min_percentage=rec.get("min_percentage"),
                min_cgpa=rec.get("min_cgpa"),
                min_twelfth_percentage=rec.get("min_twelfth_percentage"),
                min_tenth_percentage=rec.get("min_tenth_percentage"),
                # Demographics
                eligible_states=json.dumps(rec.get("eligible_states") or []),
                eligible_categories=json.dumps(rec.get("eligible_categories") or []),
                eligible_genders=json.dumps(rec.get("eligible_genders") or []),
                eligible_nationality=rec.get("eligible_nationality"),
                for_differently_abled=rec.get("for_differently_abled"),
                # Financial
                max_annual_income=rec.get("max_annual_income"),
                min_annual_income=rec.get("min_annual_income"),
                # Documents
                required_documents=json.dumps(rec.get("required_documents") or []),
                additional_rules=rec.get("additional_rules"),
                is_demo=rec.get("is_demo", True),
            )
            session.add(scholarship)

        await session.commit()
        result = await session.execute(select(Scholarship))
        count = len(result.scalars().all())
        print(f"Seeded {count} scholarships OK.")


if __name__ == "__main__":
    asyncio.run(seed())
