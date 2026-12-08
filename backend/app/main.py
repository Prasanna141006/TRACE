from pathlib import PurePosixPath

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.auth import router as auth_router
from app.api.matches import router as matches_router
from app.api.reports import router as reports_router
from app.api.system import router
from app.core.config import Settings
from app.core.firebase import Firebase
from app.core.http import RequestLoggingMiddleware, http_error, validation_error
from app.services.gemini_analysis import GeminiAnalysis
from app.services.report_photos import CloudReportPhotos


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(title="TRACE", version="0.1.0")
    app.state.settings = settings
    firebase = Firebase(settings.firebase_project_id, production=settings.environment == "production")
    app.state.firebase = firebase
    photo_bucket = None if firebase.emulator_enabled else settings.report_photos_bucket
    app.state.report_photos = CloudReportPhotos(firebase, photo_bucket)
    app.state.gemini = GeminiAnalysis(settings.gemini_api_key, settings.gemini_model)
    if settings.environment == "development" and settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["GET", "HEAD", "POST", "PUT", "PATCH"],
            allow_headers=["Authorization", "Content-Type"],
            expose_headers=["X-Request-ID"],
        )
    app.add_middleware(RequestLoggingMiddleware, diagnostics=settings.request_diagnostics)
    app.add_exception_handler(StarletteHTTPException, http_error)
    app.add_exception_handler(RequestValidationError, validation_error)
    app.include_router(router)
    app.include_router(auth_router)
    app.include_router(reports_router)
    app.include_router(matches_router)

    index = settings.frontend_dist / "index.html"
    assets = settings.frontend_dist / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    async def frontend(request: Request, path: str) -> FileResponse:
        first_segment = path.partition("/")[0]
        accepts_html = "text/html" in request.headers.get("accept", "")
        if (
            first_segment in {"api", "assets", "health", "ready", "docs", "redoc", "openapi.json"}
            or (path and (PurePosixPath(path).suffix or not accepts_html))
            or not index.is_file()
        ):
            raise HTTPException(404, "Not Found")
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    return app


app = create_app()
