from pathlib import Path
from typing import Literal, Optional
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import DB_PATH
from .generator import generate
from .pipeline import process
from .store import Store

app = FastAPI(title="Dispute desk")
store = Store(DB_PATH)


class NewDispute(BaseModel):
    reason: Literal["duplicate", "not_received", "fraud", "subscription"]
    merchant: str
    amount: float = Field(gt=0, le=10_000_000)
    message: str = Field(min_length=3, max_length=2000)
    days_since_txn: int = Field(default=1, ge=0, le=3650)
    card_present: bool = False
    foreign_txn: bool = False
    duplicate_count: int = Field(default=0, ge=0, le=100)
    delivery_status: str = "n/a"
    cancel_notice: bool = False
    prior_disputes: int = Field(default=0, ge=0, le=100)


class Resolution(BaseModel):
    action: Literal["refund", "decline"]


@app.post("/api/seed")
def seed(n: int = 30):
    existing = {r["case"]["id"] for r in store.list()}
    added = 0
    for case, _label in generate(min(n, 500)):
        if case["id"] not in existing:
            store.save(case, process(case))
            added += 1
    return {"added": added}


@app.post("/api/cases", status_code=201)
def create(body: NewDispute):
    case = {**body.model_dump(), "id": f"DSP-{uuid4().hex[:12].upper()}"}
    result = process(case)
    store.save(case, result)
    return store.get(case["id"])


@app.get("/api/cases")
def cases(status: Optional[str] = None):
    return store.list(status)


@app.get("/api/cases/{case_id}")
def case(case_id: str):
    item = store.get(case_id)
    if not item:
        raise HTTPException(404, "Case not found")
    item["audit"] = store.audit(case_id)
    return item


@app.post("/api/cases/{case_id}/resolve")
def resolve(case_id: str, body: Resolution, idempotency_key: str = Header(...)):
    try:
        return store.resolve(case_id, body.action, idempotency_key)
    except LookupError:
        raise HTTPException(404, "Case not found")
    except ValueError as err:
        raise HTTPException(409, str(err))


@app.get("/health")
def health():
    return {"status": "ok", "service": "dispute-desk"}


@app.get("/api/cases/{case_id}/audit")
def audit(case_id: str):
    if not store.get(case_id):
        raise HTTPException(404, "Case not found")
    return store.audit(case_id)


@app.get("/api/stats")
def stats():
    return store.stats()


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="ui")
