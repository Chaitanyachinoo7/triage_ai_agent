import os

from fastapi.testclient import TestClient


def test_api_key_required() -> None:
    os.environ["OPENAI_API_KEY"] = "x"
    os.environ["SERVICE_API_KEY"] = "k"
    os.environ["ATLASSIAN_BASE_URL"] = "https://example.atlassian.net"
    os.environ["ATLASSIAN_EMAIL"] = "a@example.com"
    os.environ["ATLASSIAN_API_TOKEN"] = "t"

    from app.main import app

    with TestClient(app) as client:
        r = client.get("/healthz")
        assert r.status_code == 200

        r = client.post("/v1/triage", json={"ticket": {"subject": "s", "body": "b"}})
        assert r.status_code == 401

        r = client.post(
            "/v1/triage",
            headers={"X-API-Key": "k"},
            json={"ticket": {"subject": "s", "body": "b"}},
        )
        assert r.status_code == 503
