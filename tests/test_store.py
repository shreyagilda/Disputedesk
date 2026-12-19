import json

import pytest

from app.store import Store


def test_store_persists_only_screened_message(tmp_path):
    store = Store(str(tmp_path / "privacy.db"))
    case = {"id": "DSP-PRIVACY", "amount": 100, "message": "Email me at person@example.com"}
    result = {"status": "pending_approval", "message": "Email me at [email]", "source": "keyword"}
    store.save(case, result)
    saved = store.get("DSP-PRIVACY")
    assert "person@example.com" not in json.dumps(saved)
    assert "[email]" in saved["case"]["message"]


def test_idempotency_key_is_bound_to_case_and_action(tmp_path):
    store = Store(str(tmp_path / "idempotency.db"))
    for case_id in ("DSP-1", "DSP-2"):
        store.save({"id": case_id, "amount": 100, "message": "safe"},
                   {"status": "pending_approval", "message": "safe", "source": "rule"})
    store.resolve("DSP-1", "refund", "unique-key")
    with pytest.raises(ValueError, match="different case or action"):
        store.resolve("DSP-2", "refund", "unique-key")
    with pytest.raises(ValueError, match="different case or action"):
        store.resolve("DSP-1", "decline", "unique-key")


def test_resolution_writes_human_audit_event(tmp_path):
    store = Store(str(tmp_path / "audit.db"))
    store.save({"id": "DSP-AUDIT", "amount": 100, "message": "safe"},
               {"status": "pending_approval", "message": "safe", "source": "rule"})
    store.resolve("DSP-AUDIT", "decline", "audit-key")
    events = store.audit("DSP-AUDIT")
    assert [event["event"] for event in events] == ["case_created", "case_resolved"]
    assert events[-1]["actor"] == "human"
