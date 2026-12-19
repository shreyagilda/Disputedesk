"""Deterministic policy. Returns (outcome, confidence, rule) or None when a case needs judgement."""


def decide(c):
    reason = c["reason"]
    if reason == "duplicate":
        if c["duplicate_count"] >= 1:
            return "refund", 0.97, "duplicate_charge"
        return "reject", 0.90, "no_duplicate_found"
    if reason == "not_received":
        status, days = c["delivery_status"], c["days_since_txn"]
        if status == "delivered_signed":
            return "reject", 0.92, "signed_delivery"
        if status == "not_delivered" and days > 14:
            return "refund", 0.93, "undelivered_past_window"
        if status == "in_transit" and days <= 14:
            return "reject", 0.85, "inside_delivery_window"
    elif reason == "fraud":
        if c["foreign_txn"] and not c["card_present"]:
            return "refund", 0.95, "foreign_card_not_present"
        if c["card_present"] and c["prior_disputes"] >= 2:
            return "escalate", 0.90, "repeat_dispute_pattern"
    elif reason == "subscription":
        if c["cancel_notice"]:
            return "refund", 0.94, "billed_after_cancellation"
    return None
