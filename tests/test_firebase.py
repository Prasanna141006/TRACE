from datetime import datetime, timezone
from threading import Event
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from firebase_admin import auth
from google.api_core.exceptions import DeadlineExceeded, Forbidden
from pydantic import ValidationError

from app.api import auth as auth_api
from app.core.config import Settings
from app.main import create_app
from app.models.auth import AuthenticatedUser
from app.services.matches import get_match
from app.services.messages import get_message
from app.services.notifications import get_notification
from app.services.recovery_cases import get_recovery_case
from app.services.reports import get_report
from app.services.users import get_own_profile
from app.services.verification_sessions import get_verification_session


@pytest.fixture
def client(monkeypatch):
    settings = Settings(environment="development", firebase_project_id="demo-trace-test")
    app = create_app(settings)
    monkeypatch.setattr(app.state.firebase, "ensure_local_adc", lambda: None)
    with TestClient(app) as client:
        yield client


@pytest.mark.parametrize("authorization", [None, "Basic abc", "Bearer " + "x" * 8193])
def test_me_rejects_missing_or_invalid_bearer(client, authorization):
    headers = {"Authorization": authorization} if authorization else {}
    response = client.get("/api/me", headers=headers)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_me_uses_only_verified_uid_and_strips_private_claims(client, monkeypatch):
    verify = Mock(return_value={"uid": "verified-user", "email": "private@example.test",
                                "phone_number": "+15555550100"})
    monkeypatch.setattr(auth, "verify_id_token", verify)
    response = client.get("/api/me?uid=another-user", headers={"Authorization": "Bearer test-token"})
    assert response.status_code == 200
    assert response.json() == {"uid": "verified-user"}
    assert response.headers["cache-control"] == "no-store"
    assert verify.call_args.args == ("test-token",)
    assert verify.call_args.kwargs["check_revoked"] is True
    assert verify.call_args.kwargs["app"].project_id == "demo-trace-test"


@pytest.mark.parametrize("error", [
    auth.InvalidIdTokenError("invalid"), auth.ExpiredIdTokenError("expired", None),
    auth.RevokedIdTokenError("revoked"), auth.UserDisabledError("disabled"),
    auth.UserNotFoundError("deleted"),
])
def test_me_rejects_unusable_token(client, monkeypatch, error):
    monkeypatch.setattr(auth, "verify_id_token", Mock(side_effect=error))
    response = client.get("/api/me", headers={"Authorization": "Bearer test-token"})
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == 'Bearer error="invalid_token"'


def test_me_handles_firebase_unavailability(client, monkeypatch):
    monkeypatch.setattr(auth, "verify_id_token", Mock(side_effect=auth.CertificateFetchError("offline", None)))
    response = client.get("/api/me", headers={"Authorization": "Bearer test-token"})
    assert response.status_code == 503
    assert "offline" not in response.text


def test_windows_without_adc_fails_before_sdk_lookup(monkeypatch, tmp_path):
    for key in ("GOOGLE_APPLICATION_CREDENTIALS", "GCE_METADATA_HOST", "GCE_METADATA_IP", "GCE_METADATA_ROOT"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("CLOUDSDK_CONFIG", str(tmp_path))
    app = create_app(Settings(environment="development", firebase_project_id="demo-trace-test"))
    monkeypatch.setattr(app.state.firebase, "_local_windows", True)
    verify = Mock()
    monkeypatch.setattr(auth, "verify_id_token", verify)
    with TestClient(app) as client:
        response = client.get("/api/matches", headers={"Authorization": "Bearer test-token"})
    assert response.status_code == 503
    assert "Application Default Credentials" in response.json()["error"]["message"]
    verify.assert_not_called()


def test_firebase_auth_deadline_returns_a_gateway_timeout(client, monkeypatch):
    release = Event()
    def verify(*args, **kwargs):
        release.wait(timeout=1)
        return {"uid": "test-user"}

    monkeypatch.setattr(auth, "verify_id_token", verify)
    monkeypatch.setattr(auth_api, "AUTH_REQUEST_TIMEOUT", 0.02)
    try:
        response = client.get("/api/me", headers={"Authorization": "Bearer test-token"})
        assert response.status_code == 504
        assert "authentication timed out" in response.json()["error"]["message"]
    finally:
        release.set()


@pytest.mark.parametrize(("failure", "status"), [(DeadlineExceeded("detail"), 504), (Forbidden("detail"), 503)])
def test_reports_return_safe_firestore_errors(client, monkeypatch, failure, status):
    monkeypatch.setattr(auth, "verify_id_token", Mock(return_value={"uid": "test-user"}))
    db = Mock()
    db.collection.side_effect = failure
    monkeypatch.setattr(client.app.state.firebase, "database", lambda: db)
    response = client.get("/api/reports", headers={"Authorization": "Bearer test-token"})
    assert response.status_code == status
    assert "Firestore" in response.json()["error"]["message"]
    assert "detail" not in response.text


def test_production_rejects_emulator_environment(monkeypatch):
    monkeypatch.setenv("FIREBASE_AUTH_EMULATOR_HOST", "127.0.0.1:9099")
    with pytest.raises(RuntimeError, match="require a demo project in development"):
        create_app(Settings(environment="production", firebase_project_id="demo-trace-test"))


NOW = datetime.now(timezone.utc)


@pytest.mark.parametrize(("reader", "collection", "fields"), [
    (get_report, "reports", {"kind": "lost", "title": "Notebook"}),
    (get_match, "matches", {"report_id": "report-one", "score": 0.8}),
    (get_verification_session, "verificationSessions", {"report_id": "report-one", "expires_at": NOW}),
    (get_recovery_case, "recoveryCases", {"report_id": "report-one", "status": "open"}),
    (get_message, "messages", {"recovery_case_id": "case-one", "body": "Test message"}),
    (get_notification, "notifications", {"summary": "Test notification"}),
])
def test_owned_firestore_reads(reader, collection, fields):
    db = Mock()
    document = db.collection.return_value.document.return_value
    document.get.return_value.to_dict.return_value = {
        **fields, "owner_uid": "owner", "created_at": NOW,
        "email": "private@example.test", "phone": "+15555550100",
    }
    record = reader(db, AuthenticatedUser(uid="owner"), "record-one")
    assert record.id == "record-one"
    assert all(name not in record.model_dump() for name in ("email", "phone"))
    db.collection.assert_called_with(collection)
    assert reader(db, AuthenticatedUser(uid="another-user"), "record-one") is None
    with pytest.raises(ValidationError):
        reader(db, AuthenticatedUser(uid="owner"), "../record-one")


def test_profile_uses_authenticated_document_id():
    db = Mock()
    collection = db.collection.return_value
    collection.document.return_value.get.return_value.to_dict.return_value = {
        "uid": "ignored", "email": "private@example.test", "created_at": NOW,
    }
    profile = get_own_profile(db, AuthenticatedUser(uid="owner"))
    collection.document.assert_called_once_with("owner")
    assert profile.model_dump() == {"uid": "owner", "created_at": NOW}
