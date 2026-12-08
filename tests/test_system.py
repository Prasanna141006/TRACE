import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def client(tmp_path):
    settings = Settings(environment="development", frontend_dist=tmp_path)
    with TestClient(create_app(settings)) as client:
        yield client


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["x-request-id"]


def test_ready_in_development_without_a_frontend_build(client):
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_api_info(client):
    response = client.get("/api")
    assert response.status_code == 200
    assert response.json() == {"service": "trace", "name": "TRACE", "version": "0.1.0"}


def test_missing_api_route_has_json_error(client):
    response = client.get("/api/missing", headers={"Accept": "text/html"})
    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "not_found",
            "message": "Not Found",
            "request_id": response.headers["x-request-id"],
        }
    }


@pytest.mark.parametrize("origin, allowed", [("http://localhost:5173", True), ("https://example.com", False)])
def test_development_cors(client, origin, allowed):
    response = client.get("/api", headers={"Origin": origin})
    assert response.headers.get("access-control-allow-origin") == (origin if allowed else None)


def test_production_readiness_requires_frontend(tmp_path):
    with TestClient(create_app(Settings(environment="production", frontend_dist=tmp_path))) as client:
        assert client.get("/health").status_code == 200
        response = client.get("/ready")
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "service_unavailable"


def test_production_serves_frontend_and_preserves_api_routes(tmp_path):
    (tmp_path / "index.html").write_text("<html>TRACE</html>", encoding="utf-8")
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "index.js").write_text("export {}", encoding="utf-8")

    with TestClient(create_app(Settings(environment="production", frontend_dist=tmp_path))) as client:
        assert client.get("/ready").json() == {"status": "ready"}
        assert client.get("/").text == "<html>TRACE</html>"
        route = client.get("/service-status", headers={"Accept": "text/html"})
        assert route.text == "<html>TRACE</html>"
        assert route.headers["cache-control"] == "no-cache"
        assert client.get("/assets/index.js").text == "export {}"
        assert client.get("/assets/missing.js").status_code == 404
        assert client.get("/api/missing", headers={"Accept": "text/html"}).status_code == 404
        response = client.get("/api", headers={"Origin": "http://localhost:5173"})
        assert "access-control-allow-origin" not in response.headers
