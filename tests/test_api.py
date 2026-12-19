import os
import tempfile

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

client = TestClient(app)


def pending_id():
    client.post("/api/seed?n=40")
    return client.get("/api/cases?status=pending_approval").json()[0]["case"]["id"]


def test_resolve_is_idempotent():
    cid = pending_id()
    h = {"Idempotency-Key": "k-1"}
    first = client.post(f"/api/cases/{cid}/resolve", json={"action": "refund"}, headers=h)
    again = client.post(f"/api/cases/{cid}/resolve", json={"action": "refund"}, headers=h)
    assert first.status_code == 200 and first.json() == again.json()


def test_cannot_resolve_twice_with_new_key():
    cid = pending_id()
    client.post(f"/api/cases/{cid}/resolve", json={"action": "decline"}, headers={"Idempotency-Key": "a"})
    r = client.post(f"/api/cases/{cid}/resolve", json={"action": "refund"}, headers={"Idempotency-Key": "b"})
    assert r.status_code in (404, 409)


def test_key_header_required():
    assert client.post("/api/cases/DSP-00001/resolve", json={"action": "refund"}).status_code == 422


def test_idempotency_key_cannot_be_reused_for_different_action():
    cid = pending_id()
    headers = {"Idempotency-Key": "bound-key"}
    first = client.post(f"/api/cases/{cid}/resolve", json={"action": "refund"}, headers=headers)
    second = client.post(f"/api/cases/{cid}/resolve", json={"action": "decline"}, headers=headers)
    assert first.status_code == 200
    assert second.status_code == 409


def test_case_response_contains_audit_events():
    cid = pending_id()
    response = client.get(f"/api/cases/{cid}")
    assert response.status_code == 200
    assert response.json()["audit"][0]["event"] == "case_created"


def test_health_endpoint():
    assert client.get("/health").json()["status"] == "ok"
