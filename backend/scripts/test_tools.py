"""Quick test of tool functions in isolation."""
import asyncio, sys, os
os.chdir(r'C:\Users\gtopa\AI-scholarship-agent\backend')
sys.path.insert(0, '.')

async def main():
    from app.database import AsyncSessionLocal, init_db
    from app.models.profile import Profile
    from app.agent.tools import ToolContext, mock_explore_workflow, mock_fill_form
    from sqlalchemy import select, text
    import uuid

    async with AsyncSessionLocal() as db:
        # Create a profile directly
        test_id = str(uuid.uuid4())
        await db.execute(text("""
            INSERT INTO profiles (id, created_at, updated_at, full_name, state, category,
                education_level, course, branch, percentage, annual_income)
            VALUES (:id, datetime('now'), datetime('now'), 'Kavya Nair', 'Kerala', 'obc',
                'ug', 'B.Tech', 'Computer Science', 81.0, 290000)
        """), {"id": test_id})
        await db.commit()

        p = (await db.execute(select(Profile).where(Profile.id == test_id))).scalar_one()
        print(f"Profile: {p.id} | {p.full_name} | pct={p.percentage} | cat={p.category}")

        ctx = ToolContext(db=db)
        wf = await mock_explore_workflow(ctx, "test-session")
        steps = wf['discovered_steps']
        print(f"Workflow steps: {len(steps)}")
        for s in steps:
            print(f"  {s['type']} field_key={s.get('field_key','')}")

        fill = await mock_fill_form(ctx, "test-session", test_id, steps)
        print(f"\nFill: filled={fill['filled_count']} missing={fill['missing_count']}")
        for f in fill.get('filled_fields', []):
            print(f"  FILLED  {f['field_key']} = {f['value']}")
        for m in fill.get('missing_fields', []):
            print(f"  MISSING {m['field_key']}")

        # Cleanup
        await db.execute(text("DELETE FROM profiles WHERE id = :id"), {"id": test_id})
        await db.commit()

asyncio.run(main())
