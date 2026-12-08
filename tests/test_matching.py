from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from firebase_admin import auth
from pydantic import SecretStr

from app.core.config import Settings
from app.main import create_app
from app.models.matching import ItemAnalysis, ReportAnalysis
from app.models.reporting import StoredReport
from app.services import gemini_analysis
from app.services.gemini_analysis import GeminiAnalysis, GeminiUnavailable
from app.services.match_scoring import rank_pair
from app.services.report_photos import PhotoStorageUnavailable

NOW = datetime(2026, 12, 8, 7, 30, tzinfo=timezone.utc)
OWNER = {"Authorization": "Bearer owner"}
OTHER = {"Authorization": "Bearer other"}


def item(**changes):
    return ItemAnalysis.model_validate({
        "category": "electronics", "subtype": "camera", "main_colour": "navy",
        "secondary_colours": [], "brand": "Example", "visible_text": [], "shape": "rectangular",
        "material": "metal", "approximate_size": None, "distinctive_features": ["white sticker"],
        "accessories": [], "markings": [], "uncertainty": [], "missing_information": ["size"], **changes,
    })


def report(id, uid, kind, **changes):
    return StoredReport.model_validate({
        "id": id, "owner_uid": uid, "kind": kind, "category": "electronics", "title": "Navy camera",
        "colour": "navy", "description": "Small navy camera with a white sticker", "distinctive_features": "white sticker",
        "created_at": NOW, "updated_at": NOW,
        "occurred_at": NOW + (timedelta(hours=1) if kind == "found" else timedelta()),
        "location": {"station_id": "ameerpet", "level": "platform", "zone": "platforms"},
        "status": "open", "has_photo": False, "submission_hash": "a" * 64, **changes,
    })


def test_scoring_uses_requested_weights_and_caps_text_only_confidence():
    source, candidate = report("lost", "owner", "lost"), report("found", "other", "found")
    visual = ReportAnalysis(attributes=item(), image_used=True)
    text = visual.model_copy(update={"image_used": False})
    with_photos = rank_pair(source, candidate, visual, visual)
    without_photos = rank_pair(source, candidate, visual, text)
    assert with_photos.score == without_photos.score == 1
    assert with_photos.confidence == "high"
    assert without_photos.confidence == "medium"
    assert "photo evidence was unavailable" in without_photos.explanation

    changed = ReportAnalysis(attributes=item(main_colour="green"), image_used=True)
    conflict = rank_pair(source, candidate, visual, changed)
    assert conflict.score == round(0.65 + 0.35 * 2 / 3, 4)
    assert "Main colour" in conflict.conflicting_attributes
    assert conflict.confidence == "medium"


@pytest.mark.parametrize("candidate", [
    report("source", "owner", "found"),
    report("another-lost", "owner", "lost"),
    report("resolved", "other", "found", status="resolved"),
    report("too-early", "other", "found", occurred_at=NOW - timedelta(hours=3)),
])
def test_scoring_excludes_ineligible_pairs(candidate):
    evidence = ReportAnalysis(attributes=item(), image_used=False)
    assert rank_pair(report("source", "owner", "lost"), candidate, evidence, evidence) is None


def test_gemini_adapter_passes_inline_image_and_validates_output(monkeypatch):
    provider = Mock()
    provider.models.generate_content.return_value.text = item().model_dump_json()
    connection = Mock()
    connection.return_value.__enter__ = Mock(return_value=provider)
    connection.return_value.__exit__ = Mock(return_value=False)
    monkeypatch.setattr(gemini_analysis.genai, "Client", connection)
    engine = GeminiAnalysis(SecretStr("test-only-key"), "test-model")
    result = engine.analyse(report("lost", "owner", "lost", description="Item info owner@example.test"), b"image")
    request = provider.models.generate_content.call_args.kwargs
    assert request["model"] == "test-model"
    assert request["contents"].parts[1].inline_data.data == b"image"
    assert "owner@example.test" not in request["contents"].parts[0].text
    assert request["config"].response_mime_type == "application/json"
    assert result.image_used and result.attributes.subtype == "camera"
    provider.models.generate_content.return_value.text = '{"invented": true}'
    with pytest.raises(GeminiUnavailable, match="invalid item analysis"):
        engine.analyse(report("lost", "owner", "lost"), None)


class Snapshot:
    def __init__(self, id, data):
        self.id, self.data = id, data

    def to_dict(self):
        return self.data.copy() if self.data is not None else None


class Reference:
    def __init__(self, collection, id):
        self.collection, self.id = collection, id

    def get(self, **options):
        return Snapshot(self.id, self.collection.get(self.id))


class Query:
    def __init__(self, rows):
        self.rows = rows

    def where(self, *, filter):
        assert filter.op_string == "=="
        key = filter.field_path.split(".")
        def value(snapshot):
            data = snapshot.data
            for field in key:
                data = data.get(field, {}) if isinstance(data, dict) else None
            return data
        return Query([row for row in self.rows if value(row) == filter.value])

    def limit(self, count):
        return Query(self.rows[:count])

    def stream(self, **options):
        return iter(self.rows)


class Collection:
    def __init__(self, data):
        self.data = data

    def document(self, id):
        return Reference(self.data, id)

    def where(self, *, filter):
        return Query([Snapshot(id, data) for id, data in self.data.items()]).where(filter=filter)


class Batch:
    def set(self, ref, value):
        ref.collection[ref.id] = value

    def delete(self, ref):
        del ref.collection[ref.id]

    def commit(self, **options):
        pass


@pytest.fixture
def matching(monkeypatch):
    docs = {
        "reports": {
            "source": report("source", "owner", "lost", has_photo=True).model_dump(exclude={"id"}),
            "candidate": report("candidate", "other", "found", title="Private title from the finder").model_dump(exclude={"id"}),
            "resolved": report("resolved", "other", "found", status="resolved").model_dump(exclude={"id"}),
        },
        "matches": {},
    }
    db = Mock()
    db.collection.side_effect = lambda name: Collection(docs[name])
    db.get_all.side_effect = lambda refs, **options: (ref.get() for ref in refs)
    db.batch.side_effect = Batch
    monkeypatch.setattr(auth, "verify_id_token", lambda token, **_: {"uid": token})
    app = create_app(Settings(environment="development", firebase_project_id="demo-trace-test", gemini_api_key=None))
    monkeypatch.setattr(app.state.firebase, "ensure_local_adc", lambda: None)
    monkeypatch.setattr(app.state.firebase, "database", lambda: db)
    photo_store = Mock(enabled=True)
    photo_store.read.side_effect = PhotoStorageUnavailable
    monkeypatch.setattr(app.state, "report_photos", photo_store)
    engine = Mock(spec=GeminiAnalysis)
    engine.analyse.return_value = ReportAnalysis(attributes=item(), image_used=False)
    with TestClient(app) as client:
        yield client, app, docs, engine


def test_owned_results_are_private_and_repeat_analysis_reuses_match_id(matching):
    client, app, docs, engine = matching
    app.state.gemini = engine
    url = "/api/matches/analyse/source"
    assert client.post(url).status_code == 401
    assert client.post(url, headers=OTHER).status_code == 404
    assert client.get("/api/matches?report_id=source", headers=OTHER).status_code == 404
    assert not engine.analyse.called
    response = client.post(url, headers=OWNER)
    assert response.status_code == 200
    assert response.json()["analysis"]["image_used"] is False
    first, = response.json()["matches"]
    assert first["candidate_report_id"] == "candidate"
    assert first["candidate"]["owned"] is False
    assert "Private title from the finder" not in response.text
    assert engine.analyse.call_count == 2
    assert all(call.args[1] is None for call in engine.analyse.call_args_list)
    assert client.post(url, headers=OWNER).json()["matches"] == [first]
    assert list(docs["matches"]) == [first["id"]]
    assert client.get("/api/matches?report_id=source", headers=OWNER).json() == [first]
    detail = f"/api/matches/{first['id']}"
    assert client.get(detail, headers=OTHER).status_code == 404
    assert client.get(detail, headers=OWNER).json() == first
    assert client.get("/api/reports/candidate", headers=OWNER).status_code == 404
    docs["reports"]["candidate"]["status"] = "resolved"
    assert client.get(detail, headers=OWNER).status_code == 404
    assert client.get("/api/matches", headers=OWNER).json() == []


def test_unavailable_gemini_preserves_reports_and_previous_matches(matching):
    client, app, docs, engine = matching
    url = "/api/matches/analyse/source"
    unavailable = client.post(url, headers=OWNER)
    assert unavailable.status_code == 503
    assert "not configured" in unavailable.json()["error"]["message"]
    assert not docs["matches"]

    app.state.gemini = engine
    assert client.post(url, headers=OWNER).status_code == 200
    saved = docs["matches"].copy()
    engine.analyse.side_effect = GeminiUnavailable("Gemini analysis is temporarily unavailable.")
    outage = client.post(url, headers=OWNER)
    assert outage.status_code == 503
    assert docs["matches"] == saved
    assert docs["reports"]["source"]["status"] == "open"
    assert len(docs["reports"]) == 3
