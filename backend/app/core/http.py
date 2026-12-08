from contextlib import contextmanager
from http import HTTPStatus
import logging
from time import perf_counter
from uuid import uuid4

from fastapi import Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.models.system import ErrorDetail, ErrorResponse

logger = logging.getLogger(__name__)


@contextmanager
def request_stage(request: Request, stage: str):
    if not getattr(request.state, "diagnostics", False):
        yield
        return
    fields = {"request_id": request.state.request_id, "stage": stage}
    started = perf_counter()
    logger.info("Stage started", extra=fields)
    try:
        yield
    except Exception as error:
        logger.info(
            "Stage failed", extra={**fields, "error_type": type(error).__name__,
                                   "duration_ms": round((perf_counter() - started) * 1000, 2)},
        )
        raise
    else:
        logger.info("Stage completed", extra={**fields, "duration_ms": round((perf_counter() - started) * 1000, 2)})


def error_response(
    request: Request, status: int, code: str, message: str, headers: dict[str, str] | None = None
) -> JSONResponse:
    error = ErrorDetail(
        code=code, message=message, request_id=getattr(request.state, "request_id", None)
    )
    return JSONResponse(
        status_code=status, content=ErrorResponse(error=error).model_dump(), headers=headers
    )


async def http_error(request: Request, error: HTTPException) -> Response:
    if error.status_code < 200 or error.status_code in (204, 205, 304):
        return Response(status_code=error.status_code, headers=error.headers)
    status = HTTPStatus._value2member_map_.get(error.status_code)
    message = error.detail if isinstance(error.detail, str) else (status.phrase if status else "Request failed")
    code = status.name.lower() if status else "http_error"
    return error_response(request, error.status_code, code, message, error.headers)


async def validation_error(request: Request, _error: RequestValidationError) -> JSONResponse:
    return error_response(request, 422, "validation_error", "The request contains invalid data.")


class RequestLoggingMiddleware:
    def __init__(self, app: ASGIApp, diagnostics: bool = False) -> None:
        self.app = app
        self.diagnostics = diagnostics

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid4().hex
        state = scope.setdefault("state", {})
        state["request_id"] = request_id
        state["diagnostics"] = self.diagnostics and scope["path"].startswith("/api/")
        started = perf_counter()
        status_code = 500
        response_started = False
        if state["diagnostics"]:
            logger.info("Request started", extra={"request_id": request_id, "method": scope["method"]})

        async def send_response(message: Message) -> None:
            nonlocal status_code, response_started
            if message["type"] == "http.response.start":
                response_started = True
                status_code = message["status"]
                message.setdefault("headers", []).append((b"x-request-id", request_id.encode()))
            await send(message)

        try:
            await self.app(scope, receive, send_response)
        except Exception as error:
            logger.error("Request failed", extra={"request_id": request_id, "error_type": type(error).__name__})
            if response_started:
                raise
            response = error_response(
                Request(scope), 500, "internal_server_error", "An unexpected error occurred."
            )
            await response(scope, receive, send_response)
        finally:
            logger.info(
                "Request completed",
                extra={
                    "request_id": request_id,
                    "method": scope["method"],
                    "route": getattr(scope.get("route"), "path", None),
                    "status_code": status_code,
                    "duration_ms": round((perf_counter() - started) * 1000, 2),
                },
            )
