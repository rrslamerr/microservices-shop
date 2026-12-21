from fastapi import APIRouter, HTTPException, status

from app.api.dependencies.health import HealthServiceDep

router = APIRouter(prefix="/health", tags=["Health"], include_in_schema=False)


@router.get("/live")
async def liveness_check() -> dict[str, str]:
    return {"status": "alive"}


@router.get("/ready")
async def readiness_check(service: HealthServiceDep) -> dict[str, str]:
    if not await service.check_readiness():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not ready",
        )
    return {"status": "ready"}
