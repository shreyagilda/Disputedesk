"""Synthetic card-dispute cases with a known correct outcome."""
import random

MERCHANTS = ["Zepto", "Myntra", "Swiggy", "MakeMyTrip", "Croma", "Nykaa", "Netflix", "Spotify", "Ola", "BigBasket"]
REASONS = ["duplicate", "not_received", "fraud", "subscription"]
CUE_NOISE = 0.12


def _pick(rng, cues):
    """cues: list of (message, label). Occasionally the evidence contradicts the claim,
    and occasionally the message carries no usable evidence at all."""
    if rng.random() < 0.10:
        return "I don't recognise this and want my money back.", rng.choice(["refund", "reject"])
    msg, label = rng.choice(cues)
    if label != "escalate" and rng.random() < CUE_NOISE:
        label = "reject" if label == "refund" else "refund"
    return msg, label


def make_case(rng, n):
    reason = rng.choice(REASONS)
    merchant = rng.choice(MERCHANTS)
    amount = round(rng.uniform(150, 2500) if rng.random() < 0.6 else rng.uniform(2500, 18000), 2)
    case = {
        "id": f"DSP-{n:05d}", "reason": reason, "merchant": merchant, "amount": amount,
        "days_since_txn": rng.randint(1, 60), "card_present": rng.random() < 0.5,
        "foreign_txn": False, "duplicate_count": 0, "delivery_status": "n/a",
        "cancel_notice": False, "prior_disputes": rng.choices([0, 1, 2, 4], [60, 20, 12, 8])[0],
    }
    if reason == "duplicate":
        case["duplicate_count"] = rng.choice([0, 1, 1, 1])
        label = "refund" if case["duplicate_count"] else "reject"
        msg = f"I was charged twice at {merchant} for the same order."
    elif reason == "not_received":
        case["delivery_status"] = rng.choice(["delivered_signed", "not_delivered", "in_transit", "no_tracking"])
        s, d = case["delivery_status"], case["days_since_txn"]
        if s == "delivered_signed":
            label, msg = "reject", f"My {merchant} order never reached me."
        elif s == "not_delivered" and d > 14:
            label, msg = "refund", f"My {merchant} order never reached me."
        elif s == "in_transit" and d <= 14:
            label, msg = "reject", f"My {merchant} order has not arrived yet."
        else:
            msg, label = _pick(rng, [
                ("The courier confirmed the parcel is lost.", "refund"),
                ("It has not shown up yet and I have not contacted the courier.", "escalate"),
            ])
    elif reason == "fraud":
        scenario = rng.choice(["foreign", "repeat", "other"])
        if scenario == "foreign":
            case.update(foreign_txn=True, card_present=False)
            label, msg = "refund", "I was not in that country and did not make this payment."
        elif scenario == "repeat":
            case.update(card_present=True, prior_disputes=rng.choice([2, 4]))
            label, msg = "escalate", "I did not make this payment."
        else:
            case.update(card_present=False, prior_disputes=rng.choice([0, 1]))
            msg, label = _pick(rng, [
                ("I never got an OTP for this payment.", "refund"),
                ("Someone in my family may have used the card.", "reject"),
            ])
    else:
        case["cancel_notice"] = rng.random() < 0.4
        if case["cancel_notice"]:
            label, msg = "refund", f"I cancelled {merchant} last month and was still billed."
        else:
            msg, label = _pick(rng, [
                ("I tried cancelling in the app but it kept failing.", "escalate"),
                ("I forgot to cancel the trial in time.", "reject"),
            ])
    case["message"] = msg
    return case, label


def generate(n, seed=7):
    rng = random.Random(seed)
    return [make_case(rng, i + 1) for i in range(n)]
