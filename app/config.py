import os

REFUND_LIMIT = float(os.getenv("REFUND_LIMIT", 5000))
MIN_CONFIDENCE = float(os.getenv("MIN_CONFIDENCE", 0.7))
DB_PATH = os.getenv("DB_PATH", "disputes.db")
MODEL = os.getenv("DISPUTE_MODEL", "claude-sonnet-4-5")
