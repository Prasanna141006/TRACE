from datetime import datetime, timezone
from hashlib import sha256
from uuid import UUID

from google.api_core.exceptions import Conflict
from google.cloud.firestore_v1 import Client, DocumentReference
from google.cloud.firestore_v1.base_query import FieldFilter

from app.core.firebase import FIRESTORE_RPC
from app.models.auth import AuthenticatedUser
from app.models.firestore import Report
from app.models.reporting import ReportCreate, ReportPage, ReportSummary, Status, StoredReport
from app.services.documents import read_owned
from app.services.report_photos import PhotoStorage, PhotoStorageUnavailable, prepare_photo

REPORTS = "reports"
PAGE_SIZE = 20


class SubmissionConflict(ValueError):
    pass


class ReportNotFound(LookupError):
    pass


def get_report(db: Client, user: AuthenticatedUser, record_id: str) -> Report | None:
    return read_owned(db, user, REPORTS, record_id, Report)


def get_report_detail(db: Client, user: AuthenticatedUser, record_id: str) -> StoredReport:
    report = read_owned(db, user, REPORTS, record_id, StoredReport)
    if report is None:
        raise ReportNotFound
    return report


def photo_key(report_id: str, submission_hash: str) -> str:
    return f"reports/{report_id}/{submission_hash}.jpg"


def _existing_submission(ref: DocumentReference, uid: str, fingerprint: str) -> StoredReport | None:
    data = ref.get(**FIRESTORE_RPC).to_dict()
    if data is None:
        return None
    if data.get("owner_uid") != uid or data.get("submission_hash") != fingerprint:
        raise SubmissionConflict
    return StoredReport.model_validate({**data, "id": ref.id})


def create_report(
    db: Client, photos: PhotoStorage, user: AuthenticatedUser, submission_id: UUID,
    payload: ReportCreate, photo: bytes | None,
) -> StoredReport:
    report_id = sha256(f"{user.uid}\0{submission_id}".encode()).hexdigest()
    photo_hash = sha256(photo).hexdigest() if photo is not None else ""
    fingerprint = sha256(f"{payload.model_dump_json()}\0{photo_hash}".encode()).hexdigest()
    ref = db.collection(REPORTS).document(report_id)
    existing = _existing_submission(ref, user.uid, fingerprint)
    if existing is not None:
        return existing

    if photo is not None:
        if not photos.enabled:
            raise PhotoStorageUnavailable
        photos.store(photo_key(report_id, fingerprint), prepare_photo(photo))

    now = datetime.now(timezone.utc)
    report = StoredReport(
        **payload.model_dump(), id=report_id, owner_uid=user.uid, created_at=now,
        updated_at=now, status="open", has_photo=photo is not None, submission_hash=fingerprint,
    )
    try:
        ref.create(report.model_dump(exclude={"id"}), **FIRESTORE_RPC)
    except Conflict:
        # Concurrent requests with the same submission key converge on the first saved report.
        existing = _existing_submission(ref, user.uid, fingerprint)
        if existing is None:
            raise SubmissionConflict from None
        return existing
    return report


def list_reports(db: Client, user: AuthenticatedUser, cursor: str | None) -> ReportPage:
    collection = db.collection(REPORTS)
    query = collection.where(filter=FieldFilter("owner_uid", "==", user.uid))
    query = query.order_by("created_at", direction="DESCENDING").order_by("__name__", direction="DESCENDING")
    if cursor:
        snapshot = collection.document(cursor).get(**FIRESTORE_RPC)
        data = snapshot.to_dict()
        if data is None or data.get("owner_uid") != user.uid:
            raise ReportNotFound
        query = query.start_after(snapshot)

    snapshots = list(query.limit(PAGE_SIZE + 1).stream(**FIRESTORE_RPC))
    items = [
        ReportSummary.model_validate({**(snapshot.to_dict() or {}), "id": snapshot.id})
        for snapshot in snapshots[:PAGE_SIZE]
    ]
    return ReportPage(items=items, next_cursor=items[-1].id if len(snapshots) > PAGE_SIZE else None)


def set_report_status(db: Client, user: AuthenticatedUser, record_id: str, status: Status) -> StoredReport:
    report = get_report_detail(db, user, record_id)
    if report.status == status:
        return report
    changes = {"status": status, "updated_at": datetime.now(timezone.utc)}
    db.collection(REPORTS).document(record_id).update(changes, **FIRESTORE_RPC)
    return report.model_copy(update=changes)
