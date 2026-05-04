from backend.app.core.config import get_settings
from backend.app.core.database import AsyncSessionLocal

settings = get_settings()


async def get_health_status() -> dict:
    db_ok = False
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(__import__("sqlalchemy").text("SELECT 1"))
            db_ok = True
    except Exception:
        pass

    # Queue depth — graceful fallback if DB not ready
    queue_depth = 0
    if db_ok:
        try:
            from sqlalchemy import func, select
            from backend.app.db.models import ReviewerQueue
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(func.count()).where(ReviewerQueue.queue_status == "pending")
                )
                queue_depth = result.scalar() or 0
        except Exception:
            pass

    return {
        "status": "healthy" if db_ok else "degraded",
        "version": settings.app_version,
        "env": settings.app_env,
        "database": "connected" if db_ok else "disconnected",
        "shafafiya_connector": "disconnected",  # updated by connector service when live
        "queue_depth": queue_depth,
    }
