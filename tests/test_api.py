from fastapi.testclient import TestClient
import pytest
from pinform import api


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "root", tmp_path)
    monkeypatch.delenv("PINFORM_REMOTE", raising=False)
    return TestClient(api.app)


def test_revision_transaction(client, monkeypatch):
    r = client.post("/api/designs", json={"prompt": "2x4, 2 mm pitch"})
    assert r.status_code == 200, r.text
    m = r.json()
    assert len(m["geometry"]["grid"]) == 8
    assert len(m["checks"]) == 6
    assert m["checks"][0][1] == "9 valid solids"
    assert m["checks"][1][1] == "0.000 mm³"
    for suffix, signature in [("step", b"ISO-10303-21"), ("stl", b"")]:
        export = client.get("/api/designs/1/export/" + suffix)
        assert export.content.startswith(signature) and len(export.content) > 5000
    assert (
        client.post(
            "/api/designs/1/review",
            json={"decision": "Changes requested", "note": "Check drill"},
        ).status_code
        == 200
    )
    record = client.get("/api/designs/1/export/json").json()
    assert record["reviews"][0]["note"] == "Check drill"
    assert "geometry" not in record

    def fail(*args):
        raise RuntimeError("internal error")

    monkeypatch.setattr(api, "build", fail)
    failed = client.post("/api/designs", json={"prompt": "8 pins", "parent": 1})
    assert failed.json()["stage"] == "cad"
    assert "internal error" not in failed.text
    assert len(client.get("/api/designs").json()) == 1
    assert not list(api.root.glob(".pending*"))


def test_boundaries(client):
    assert (
        client.post(
            "/api/designs", json={"prompt": "8 pins", "mode": "openai"}
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/designs",
            json={"prompt": "8 pins"},
            headers={"sec-fetch-site": "cross-site"},
        ).status_code
        == 403
    )
    assert (
        client.post("/api/designs", json={"prompt": "8 pins", "parent": 99}).status_code
        == 404
    )
    assert client.get("/api/designs/1/export/py").status_code == 422
    invalid = client.post("/api/designs", json={"prompt": "9 pins"})
    assert invalid.status_code == 422 and invalid.json()["stage"] == "constraints"
    assert client.get("/api/designs").json() == []


def test_lab_scope_never_sends_to_llm(client, monkeypatch):
    monkeypatch.setattr(api, "scope", "lab")
    for mode in ("ollama", "openai", "claude"):
        assert (
            client.post(
                "/api/designs", json={"prompt": "8 pins", "mode": mode}
            ).status_code
            == 403
        )
