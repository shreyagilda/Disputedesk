"""SQLite persistence with privacy-conscious storage and transactional resolution."""
import json
import sqlite3
import threading
from copy import deepcopy

SCHEMA = """
create table if not exists cases (
    id text primary key, data text not null, result text not null,
    status text not null, resolved_by text
);
create table if not exists refunds (case_id text primary key, amount real not null);
create table if not exists idempotency (
    key text primary key, response text not null,
    case_id text, action text
);
create table if not exists audit_events (
    id integer primary key autoincrement,
    case_id text not null, event_type text not null,
    actor text not null, details text not null,
    created_at text not null default current_timestamp
);
"""


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False, timeout=10)
        self.db.execute("pragma foreign_keys=on")
        self.db.execute("pragma busy_timeout=10000")
        self.db.executescript(SCHEMA)
        # Upgrade databases created by v1 without destroying existing records.
        columns = {r[1] for r in self.db.execute("pragma table_info(idempotency)")}
        if "case_id" not in columns:
            self.db.execute("alter table idempotency add column case_id text")
        if "action" not in columns:
            self.db.execute("alter table idempotency add column action text")
        self.db.commit()
        self.lock = threading.RLock()

    def save(self, case, result):
        # Never persist the unscreened customer message. Keep only the scrubbed copy.
        safe_case = deepcopy(case)
        safe_case["message"] = result.get("message", "")
        auto = result["status"] != "pending_approval"
        with self.lock:
            self.db.execute(
                "insert into cases values (?,?,?,?,?)",
                (safe_case["id"], json.dumps(safe_case), json.dumps(result),
                 result["status"], "system" if auto else None),
            )
            if result["status"] == "refunded":
                self.db.execute("insert into refunds values (?,?)", (safe_case["id"], safe_case["amount"]))
            self.db.execute(
                "insert into audit_events(case_id,event_type,actor,details) values (?,?,?,?)",
                (safe_case["id"], "case_created", "system", json.dumps({"status": result["status"], "source": result.get("source")})),
            )
            self.db.commit()

    def _row(self, r):
        return {"case": json.loads(r[1]), "result": json.loads(r[2]), "status": r[3], "resolved_by": r[4]}

    def get(self, case_id):
        r = self.db.execute("select * from cases where id=?", (case_id,)).fetchone()
        return self._row(r) if r else None

    def list(self, status=None):
        q, args = "select * from cases", ()
        if status:
            q, args = q + " where status=?", (status,)
        return [self._row(r) for r in self.db.execute(q + " order by id", args)]

    def resolve(self, case_id, action, key):
        if not key or len(key) > 200:
            raise ValueError("Idempotency-Key must contain 1 to 200 characters")
        with self.lock:
            try:
                self.db.execute("begin immediate")
                seen = self.db.execute(
                    "select response,case_id,action from idempotency where key=?", (key,)
                ).fetchone()
                if seen:
                    if seen[1] != case_id or seen[2] != action:
                        raise ValueError("Idempotency-Key was already used for a different case or action")
                    self.db.commit()
                    return json.loads(seen[0])

                item = self.get(case_id)
                if item is None:
                    raise LookupError(case_id)
                if item["status"] != "pending_approval":
                    raise ValueError(f"case is already {item['status']}")

                status = "refunded" if action == "refund" else "declined"
                if status == "refunded":
                    self.db.execute("insert into refunds values (?,?)", (case_id, item["case"]["amount"]))
                self.db.execute("update cases set status=?, resolved_by='human' where id=?", (status, case_id))
                resp = {"case_id": case_id, "status": status, "resolved_by": "human"}
                self.db.execute(
                    "insert into idempotency(key,response,case_id,action) values (?,?,?,?)",
                    (key, json.dumps(resp), case_id, action),
                )
                self.db.execute(
                    "insert into audit_events(case_id,event_type,actor,details) values (?,?,?,?)",
                    (case_id, "case_resolved", "human", json.dumps({"action": action, "status": status})),
                )
                self.db.commit()
                return resp
            except Exception:
                self.db.rollback()
                raise

    def audit(self, case_id):
        rows = self.db.execute(
            "select event_type,actor,details,created_at from audit_events where case_id=? order by id",
            (case_id,),
        ).fetchall()
        return [{"event": r[0], "actor": r[1], "details": json.loads(r[2]), "created_at": r[3]} for r in rows]

    def stats(self):
        rows = self.list()
        by = {}
        for r in rows:
            by[r["status"]] = by.get(r["status"], 0) + 1
        auto = sum(1 for r in rows if r["resolved_by"] == "system")
        paid = self.db.execute("select coalesce(sum(amount),0) from refunds").fetchone()[0]
        return {"total": len(rows), "by_status": by,
                "auto_rate": round(auto / len(rows), 3) if rows else 0,
                "refunded_amount": round(paid, 2)}
