from . import assessor, rules
from .config import MIN_CONFIDENCE, REFUND_LIMIT
from .screen import scrub

FACT_KEYS = ("reason", "merchant", "amount", "days_since_txn", "card_present", "foreign_txn",
             "duplicate_count", "delivery_status", "cancel_notice", "prior_disputes")


def process(case, use_model=True):
    trace = []
    message, flags = scrub(case["message"])
    trace.append({"stage": "Screened message", "by": "system", "detail": ", ".join(flags) or "nothing to mask"})

    hit = rules.decide(case)
    if hit:
        outcome, confidence, rule = hit
        source, rationale = "rule", f"Policy rule: {rule.replace('_', ' ')}."
        fallback_reason = None
        trace.append({"stage": "Checked policy rules", "by": "rule", "detail": f"{outcome} ({rule})"})
    elif use_model:
        facts = {k: case[k] for k in FACT_KEYS}
        a = assessor.assess(facts, message)
        outcome, confidence, rationale = a["outcome"], a["confidence"], a["rationale"]
        source = a["engine"]
        fallback_reason = a.get("fallback_reason")
        trace.append({"stage": "No rule applied", "by": "rule", "detail": "sent for judgement"})
        trace.append({"stage": "Assessed evidence", "by": source, "detail": f"{outcome} at {confidence:.0%}"})
        if fallback_reason:
            trace.append({"stage": "Model fallback", "by": "system", "detail": fallback_reason})
    else:
        outcome, confidence, source, rationale = "escalate", 0.0, "rule", "No rule applied."
        fallback_reason = None
        trace.append({"stage": "No rule applied", "by": "rule", "detail": "escalated"})

    reasons = []
    if "instruction_like_text" in flags:
        reasons.append("Message contained instruction-like text")
    if outcome == "escalate":
        reasons.append("Needs a case handler")
    if confidence < MIN_CONFIDENCE and outcome != "escalate":
        reasons.append(f"Confidence below {MIN_CONFIDENCE:.0%}")
    if outcome == "refund" and case["amount"] > REFUND_LIMIT:
        reasons.append(f"Refund above the ₹{REFUND_LIMIT:,.0f} limit")

    if reasons:
        status = "pending_approval"
        trace.append({"stage": "Held for review", "by": "system", "detail": "; ".join(reasons)})
    else:
        status = "refunded" if outcome == "refund" else "declined"
        trace.append({"stage": "Resolved automatically", "by": "system", "detail": status})

    return {"outcome": outcome, "confidence": confidence, "source": source, "rationale": rationale,
            "status": status, "review_reasons": reasons, "message": message, "flags": flags,
            "fallback_reason": fallback_reason, "policy_version": "demo-v2.0",
            "trace": trace}
