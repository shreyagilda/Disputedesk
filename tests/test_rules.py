from app.generator import generate
from app.rules import decide


def base(**kw):
    c = {"reason": "duplicate", "merchant": "Zepto", "duplicate_count": 0, "delivery_status": "n/a", "days_since_txn": 5,
         "foreign_txn": False, "card_present": False, "prior_disputes": 0, "cancel_notice": False}
    c.update(kw)
    return c


def test_duplicate_charge_refunds():
    assert decide(base(duplicate_count=1))[0] == "refund"


def test_signed_delivery_rejects():
    assert decide(base(reason="not_received", delivery_status="delivered_signed"))[0] == "reject"


def test_lost_parcel_needs_judgement():
    assert decide(base(reason="not_received", delivery_status="no_tracking", days_since_txn=30)) is None


def test_repeat_disputer_escalates():
    assert decide(base(reason="fraud", card_present=True, prior_disputes=4))[0] == "escalate"


def test_rule_covered_cases_match_labels():
    for case, label in generate(300):
        hit = decide(case)
        if hit and "recognise" not in case["message"]:
            assert hit[0] == label
