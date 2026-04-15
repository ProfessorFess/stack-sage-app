from fastapi import APIRouter
from sqlalchemy import text

from stack_sage.db.session import get_engine

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check() -> dict:
    engine = get_engine()
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception as exc:
        db_status = f"error: {exc}"

    return {"status": "ok", "db": db_status}
