from fastapi import APIRouter

from app.core.database import test_connection

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check() -> dict[str, object]:
    await test_connection()
    return {"ok": True, "service": "edupeque-api", "database": "connected"}
