import json
from datetime import datetime, timedelta, timezone
from io import BytesIO
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from firebase_admin import auth
from google.api_core.exceptions import Conflict, Forbidden, PreconditionFailed
from PIL import Image

from app.core.config import Settings
from app.main import create_app
from app.services import report_photos
from app.services.report_photos import MAX_PHOTO_BYTES, PhotoStorageUnavailable

OWNER = {"Authorization": "Bearer owner"}
OTHER = {"Authorization": "Bearer other"}


class Snapshot:
    def __init__(self, id, data):
        self.id = id
        self.data = data

    def to_dict(self):
        return self.data.copy() if self.data is not None else None


class Document:
    def __init__(self, docs, id):
        self.docs = docs
        self.id = id

    def get(self, **options):
        return Snapshot(self.id, self.docs.get(self.id))

    def create(self, data, **options):
        if self.id in self.docs:
            raise Conflict("Document exists")
        self.docs[self.id] = data.copy()

    def update(self, changes, **options):
        self.docs[self.id].update(changes)


class ReportCollection:
    def __init__(self):
        self.docs = {}

    def document(self, id):
        return Document(self.docs, id)

    def where(self, *, filter):
        assert (filter.field_path, filter.op_string) == ("owner_uid", "==")
        rows = sorted(
            (Snapshot(id, doc) for id, doc in self.docs.items() if doc["owner_uid"] == filter.value),
            key=lambda snapshot: (snapshot.data["created_at"], snapshot.id), reverse=True,
        )
        return ReportQuery(rows)


class ReportQuery:
    def __init__(self, rows):
        self.rows = rows

    def order_by(self, field, *, direction):
        assert field in ("created_at", "__name__") and direction == "DESCENDING"
        return self

    def start_after(self, snapshot):
        index = next(i for i, row in enumerate(self.rows) if row.id == snapshot.id)
        return ReportQuery(self.rows[index + 1:])

    def limit(self, limit):
        return ReportQuery(self.rows[:limit])

    def stream(self, **options):
        return iter(self.rows)


@pytest.fixture
def reporting(monkeypatch):
    monkeypatch.setattr(auth, "verify_id_token", lambda token, **_: {"uid": token, "phone_number": "private"})
    collection = ReportCollection()
    db = Mock()
    db.collection.return_value = collection
    photos = Mock(enabled=True)
    photos.read.return_value = b"saved jpeg"
    app = create_app(Settings(environment="development", firebase_project_id="demo-trace-test"))
    monkeypatch.setattr(app.state.firebase, "ensure_local_adc", lambda: None)
    monkeypatch.setattr(app.state.firebase, "database", lambda: db)
    monkeypatch.setattr(app.state, "report_photos", photos)
    with TestClient(app) as client:
        yield client, collection.docs, photos


def report_data(**changes):
    return {
        "kind": "lost", "title": "Canvas backpack", "category": "bags", "colour": "Green",
        "description": "Canvas bag with a front pocket.", "brand": "Example",
        "distinctive_features": "White patch", "notes": "Near the stairs.",
        "occurred_at": "2026-01-01T08:30:00+05:30",
        "location": {"station_id": "ameerpet", "level": "concourse", "zone": "stairs"},
        **changes,
    }


def submit(client, *, key=None, data=None, photo=None, headers=OWNER):
    parts = {"report": (None, json.dumps(report_data() if data is None else data))}
    if photo is not None:
        parts["photo"] = ("image.png", photo, "image/png")
    return client.put(f"/api/reports/submissions/{key or uuid4()}", files=parts, headers=headers)


def test_create_and_retrieve_uses_authenticated_owner(reporting):
    client, docs, photos = reporting
    response = submit(client)
    assert response.status_code == 200
    report = response.json()
    assert report["status"] == "open"
    assert report["kind"] == "lost"
    assert report["occurred_at"] == "2026-01-01T03:00:00Z"
    assert not {"owner_uid", "submission_hash", "phone_number"} & report.keys()
    assert docs[report["id"]]["owner_uid"] == "owner"
    assert client.get(f"/api/reports/{report['id']}", headers=OWNER).json() == report
    assert client.get("/api/reports", headers=OWNER).json()["items"][0]["id"] == report["id"]
    photos.store.assert_not_called()


def test_reports_require_authentication_and_enforce_ownership(reporting):
    client, _, photos = reporting
    assert submit(client, headers={}).status_code == 401
    assert client.get("/api/reports").status_code == 401
    report = submit(client).json()
    url = f"/api/reports/{report['id']}"
    assert client.get(url, headers=OTHER).status_code == 404
    assert client.get(url + "/photo", headers=OTHER).status_code == 404
    assert client.get("/api/reports", headers=OTHER).json()["items"] == []
    assert client.get(f"/api/reports?cursor={report['id']}", headers=OTHER).status_code == 404
    assert client.patch(url + "/status", headers=OTHER, json={"status": "resolved"}).status_code == 404
    assert client.patch(url + "/status", headers=OWNER, json={"status": "resolved"}).json()["status"] == "resolved"
    assert client.patch(url + "/status", headers=OWNER, json={"status": "open"}).json()["status"] == "open"
    photos.read.assert_not_called()


@pytest.mark.parametrize("changes", [
    {"owner_uid": "other"},
    {"title": " "},
    {"occurred_at": "2026-01-01T08:30:00"},
    {"occurred_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()},
    {"location": {"station_id": "ameerpet", "level": "entrance", "zone": "platforms"}},
])
def test_invalid_values_do_not_create_records(reporting, changes):
    client, docs, _ = reporting
    assert submit(client, data=report_data(**changes)).status_code == 422
    assert docs == {}


def test_retry_returns_original_report_and_changed_payload_conflicts(reporting):
    client, docs, _ = reporting
    key = uuid4()
    created = submit(client, key=key, data=report_data(kind="found")).json()
    assert submit(client, key=key, data=report_data(kind="found")).json() == created
    assert submit(client, key=key, data=report_data(title="Different item")).status_code == 409
    assert len(docs) == 1


def test_list_paginates_by_owner(reporting):
    client, docs, _ = reporting
    report = submit(client).json()
    original = docs[report["id"]]
    for i in range(20):
        docs[f"report-{i}"] = original.copy()
    docs["foreign"] = {**original, "owner_uid": "other"}
    first = client.get("/api/reports", headers=OWNER).json()
    assert len(first["items"]) == 20
    last = client.get(f"/api/reports?cursor={first['next_cursor']}", headers=OWNER).json()
    assert len(last["items"]) == 1 and last["next_cursor"] is None
    ids = {item["id"] for item in first["items"] + last["items"]}
    assert ids == set(docs) - {"foreign"}


def test_photo_is_normalized_and_owner_only(reporting):
    client, _, photos = reporting
    buffer = BytesIO()
    exif = Image.Exif()
    exif[270] = "private source metadata"
    Image.new("RGB", (40, 30), "navy").save(buffer, format="PNG", exif=exif)
    photo = buffer.getvalue()
    key = uuid4()
    response = submit(client, key=key, photo=photo)
    assert response.status_code == 200
    report = response.json()
    assert report["has_photo"]
    assert submit(client, key=key, photo=photo).json() == report
    photos.store.assert_called_once()
    storage_key, content = photos.store.call_args.args
    assert storage_key.startswith(f"reports/{report['id']}/")
    with Image.open(BytesIO(content)) as uploaded:
        assert uploaded.format == "JPEG"
        assert not uploaded.getexif()
    route = f"/api/reports/{report['id']}/photo"
    assert client.get(route, headers=OTHER).status_code == 404
    photos.read.assert_not_called()
    stored = client.get(route, headers=OWNER)
    assert stored.content == b"saved jpeg"
    assert stored.headers["content-type"] == "image/jpeg"
    assert stored.headers["cache-control"] == "private, no-store"
    photos.read.assert_called_once_with(storage_key)


def test_invalid_large_and_unavailable_photos_do_not_save(reporting):
    client, docs, photos = reporting
    assert submit(client, photo=b"not an image").status_code == 422
    assert submit(client, photo=b"x" * (MAX_PHOTO_BYTES + 1)).status_code == 413
    photos.enabled = False
    assert submit(client, photo=b"not an image").status_code == 503
    assert docs == {}
    photos.store.assert_not_called()
    buffer = BytesIO()
    Image.new("RGB", (10, 10)).save(buffer, format="PNG")
    photos.enabled = True
    photos.store.side_effect = PhotoStorageUnavailable
    assert submit(client, photo=buffer.getvalue()).status_code == 503
    assert docs == {}
    assert submit(client).status_code == 200


def test_cloud_storage_upload_is_conditional_and_handles_iam_errors(monkeypatch):
    firebase = Mock()
    client = Mock()
    monkeypatch.setattr(report_photos, "Client", Mock(return_value=client))
    storage = report_photos.CloudReportPhotos(firebase, "private-bucket")
    blob = client.bucket.return_value.blob.return_value
    blob.upload_from_string.side_effect = PreconditionFailed("already stored")
    storage.store("reports/report/photo.jpg", b"same photo")
    blob.upload_from_string.assert_called_once_with(
        b"same photo", content_type="image/jpeg", if_generation_match=0, timeout=15, retry=None,
    )
    blob.download_as_bytes.side_effect = Forbidden("bucket not permitted")
    with pytest.raises(PhotoStorageUnavailable):
        storage.read("reports/report/photo.jpg")


def test_emulated_reports_cannot_write_to_live_bucket(monkeypatch):
    monkeypatch.setenv("FIRESTORE_EMULATOR_HOST", "127.0.0.1:8081")
    app = create_app(Settings(
        environment="development", firebase_project_id="demo-trace", report_photos_bucket="configured-bucket",
    ))
    assert not app.state.report_photos.enabled
