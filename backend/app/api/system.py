from fastapi import APIRouter, HTTPException, Request

from app.models.system import ApiInfo, ErrorResponse, HealthResponse, ReadinessResponse

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse()


@router.get("/ready", response_model=ReadinessResponse, responses={503: {"model": ErrorResponse}})
async def readiness(request: Request) -> ReadinessResponse:
    settings = request.app.state.settings
    if settings.environment == "production" and not (
        (settings.frontend_dist / "index.html").is_file()
        and (settings.frontend_dist / "assets").is_dir()
    ):
        raise HTTPException(503, "The frontend build is unavailable.")
    return ReadinessResponse()


@router.get("/api", response_model=ApiInfo)
async def api_info(request: Request) -> ApiInfo:
    return ApiInfo(
        service="trace",
        name=request.app.title,
        version=request.app.version,
    )
