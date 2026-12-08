import logging
from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager

from fastapi import APIRouter, HTTPException, Request, Response
from google.api_core.exceptions import DeadlineExceeded, FailedPrecondition, Forbidden, GoogleAPICallError
from google.auth.exceptions import GoogleAuthError
from google.cloud.firestore_v1 import Client
from pydantic import UUID4, ValidationError
from python_multipart.exceptions import MultipartParseError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from app.api.auth import CurrentUser
from app.core.http import request_stage
from app.models.firestore import DocumentId
from app.models.reporting import (
    CATEGORY_NAMES, LEVEL_ZONES, STATION_ID, STATION_NAME, ZONE_NAMES,
    LevelOption, Option, ReportCreate, ReportDetail, ReportingOptions, ReportPage, ReportStatusUpdate,
)
from app.services.report_photos import MAX_PHOTO_BYTES, InvalidPhoto, PhotoStorageUnavailable
from app.services.reports import (
    ReportNotFound, SubmissionConflict, create_report, get_report_detail, list_reports, photo_key, set_report_status,
)

router = APIRouter(tags=["reports"])
logger = logging.getLogger(__name__)
MAX_REPORT_BYTES = 32 * 1024
MAX_REQUEST_BYTES = MAX_PHOTO_BYTES + MAX_REPORT_BYTES + 16 * 1024
PRIVATE_HEADERS = {"Cache-Control": "private, no-store"}


@contextmanager
def report_database(request: Request) -> Iterator[Client]:
    try:
        with request_stage(request, "firestore.client"):
            db = request.app.state.firebase.database()
        with request_stage(request, "firestore.handler"):
            yield db
    except ReportNotFound:
        raise HTTPException(404, "Report not found.") from None
    except SubmissionConflict:
        raise HTTPException(409, "This submission was already used with different report details.") from None
    except InvalidPhoto as error:
        raise HTTPException(422, str(error)) from None
    except PhotoStorageUnavailable:
        raise HTTPException(503, "Photo storage is unavailable right now.") from None
    except DeadlineExceeded:
        raise HTTPException(504, "Firestore took too long to respond. Refresh My reports before retrying a save.") from None
    except Forbidden:
        raise HTTPException(503, "The backend service account lacks access to Firestore.") from None
    except FailedPrecondition:
        raise HTTPException(503, "Firestore is not ready for this request. Check the database and its indexes.") from None
    except (GoogleAPICallError, GoogleAuthError) as error:
        logger.warning("Report database unavailable (%s)", type(error).__name__)
        raise HTTPException(503, "Reports are temporarily unavailable. Try again shortly.") from None


class ReportRequestTooLarge(MultiPartException):
    pass


async def limited_body(request: Request) -> AsyncIterator[bytes]:
    total = 0
    async for chunk in request.stream():
        total += len(chunk)
        if total > MAX_REQUEST_BYTES:
            raise ReportRequestTooLarge("The report upload is too large.")
        yield chunk


async def report_payload(request: Request) -> tuple[ReportCreate, bytes | None]:
    if request.headers.get("content-type", "").partition(";")[0].lower().strip() != "multipart/form-data":
        raise HTTPException(415, "Send the report as multipart form data.")
    parser = MultiPartParser(request.headers, limited_body(request), max_files=1, max_fields=1, max_part_size=MAX_REPORT_BYTES)
    try:
        form = await parser.parse()
    except ReportRequestTooLarge:
        raise HTTPException(413, "The report upload is too large.") from None
    except (MultiPartException, MultipartParseError):
        raise HTTPException(400, "The report upload could not be read.") from None
    try:
        payload = form.get("report")
        photo = form.get("photo")
        if not isinstance(payload, str) or set(form) - {"report", "photo"} or len(form.multi_items()) != len(form):
            raise HTTPException(422, "Send the report details and at most one photo.")
        try:
            report = ReportCreate.model_validate_json(payload)
        except ValidationError as error:
            field = error.errors(include_input=False)[0]["loc"]
            label = field[0].replace("_", " ") if field and field[0] in ReportCreate.model_fields else None
            message = f"Check the {label} field." if label else "Check the report details and try again."
            raise HTTPException(422, message) from None
        if photo is None:
            return report, None
        if not isinstance(photo, UploadFile):
            raise HTTPException(422, "Attach a valid photo file.")
        if photo.size is not None and photo.size > MAX_PHOTO_BYTES:
            raise HTTPException(413, "Choose a photo no larger than 8 MB.")
        content = await photo.read(MAX_PHOTO_BYTES + 1)
        if len(content) > MAX_PHOTO_BYTES:
            raise HTTPException(413, "Choose a photo no larger than 8 MB.")
        return report, content
    finally:
        await form.close()


@router.get("/api/report-options", response_model=ReportingOptions)
def report_options(request: Request, _user: CurrentUser) -> ReportingOptions:
    return ReportingOptions(
        station=Option(id=STATION_ID, label=STATION_NAME),
        levels=[
            LevelOption(id=level, label=level.title(), zones=[
                Option(id=zone, label=ZONE_NAMES[zone]) for zone in zones
            ])
            for level, zones in LEVEL_ZONES.items()
        ],
        categories=[Option(id=category, label=name) for category, name in CATEGORY_NAMES.items()],
        photo_upload_enabled=request.app.state.report_photos.enabled,
        max_photo_bytes=MAX_PHOTO_BYTES,
    )


@router.put(
    "/api/reports/submissions/{submission_id}", response_model=ReportDetail,
    openapi_extra={"requestBody": {"required": True, "content": {"multipart/form-data": {
        "schema": {"type": "object", "required": ["report"], "properties": {
            "report": {"type": "string", "description": "JSON-encoded report details."},
            "photo": {"type": "string", "format": "binary", "description": "Optional JPEG, PNG, or WebP image."},
        }},
    }}}},
)
async def submit_report(request: Request, response: Response, user: CurrentUser, submission_id: UUID4) -> ReportDetail:
    payload, photo = await report_payload(request)

    def save() -> ReportDetail:
        with report_database(request) as db:
            return create_report(db, request.app.state.report_photos, user, submission_id, payload, photo)

    response.headers.update(PRIVATE_HEADERS)
    return await run_in_threadpool(save)


@router.get("/api/reports", response_model=ReportPage)
def get_reports(request: Request, response: Response, user: CurrentUser, cursor: DocumentId | None = None) -> ReportPage:
    response.headers.update(PRIVATE_HEADERS)
    with report_database(request) as db:
        return list_reports(db, user, cursor)


@router.get("/api/reports/{report_id}", response_model=ReportDetail)
def report_detail(request: Request, response: Response, user: CurrentUser, report_id: DocumentId) -> ReportDetail:
    response.headers.update(PRIVATE_HEADERS)
    with report_database(request) as db:
        return get_report_detail(db, user, report_id)


@router.patch("/api/reports/{report_id}/status", response_model=ReportDetail)
def update_status(
    request: Request, response: Response, user: CurrentUser, report_id: DocumentId, payload: ReportStatusUpdate,
) -> ReportDetail:
    response.headers.update(PRIVATE_HEADERS)
    with report_database(request) as db:
        return set_report_status(db, user, report_id, payload.status)


@router.get("/api/reports/{report_id}/photo", response_class=Response)
def report_photo(request: Request, user: CurrentUser, report_id: DocumentId) -> Response:
    with report_database(request) as db:
        report = get_report_detail(db, user, report_id)
        if not report.has_photo:
            raise ReportNotFound
        content = request.app.state.report_photos.read(photo_key(report.id, report.submission_hash))
    return Response(content, media_type="image/jpeg", headers={**PRIVATE_HEADERS, "X-Content-Type-Options": "nosniff"})
