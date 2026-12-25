"""The database: every conversation, message, TMS write and timeline event.

Plain SQLite with one shared connection and one lock. That is enough here: one
process, and each statement takes well under a millisecond. All SQL lives in
this file, so moving to Postgres later means rewriting only this file.

The key line for write-back is `idempotency_key TEXT PRIMARY KEY` on the writes
table: the database itself refuses a second row for the same intended write.
Times are stored as Unix seconds (UTC) and shown in IST by the pages.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
import uuid
from pathlib import Path

log = logging.getLogger("chat")
# Only these parts of an event go to the log. The rest can hold an address or free text.
SAFE_DETAILS = ("reason", "attempt", "intent", "action", "outcome", "status", "try", "tries", "served", "why", "language")

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
  id TEXT PRIMARY KEY, ndr_id TEXT, awb TEXT, tenant TEXT, tms_key TEXT, brand TEXT,
  reason_code TEXT, language TEXT, state TEXT, draft TEXT, outcome TEXT, ops_reason TEXT,
  takeover INTEGER DEFAULT 0, unclear_count INTEGER DEFAULT 0, ndr TEXT, attempted_at REAL,
  created_at REAL, first_contact_at REAL, last_bot_at REAL, last_customer_at REAL,
  reminder_sent_at REAL, resolved_at REAL);
CREATE INDEX IF NOT EXISTS conv_ndr ON conversations (tenant, ndr_id);
CREATE INDEX IF NOT EXISTS conv_state ON conversations (state);
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY, conversation_id TEXT, direction TEXT, text TEXT, created_at REAL);
CREATE INDEX IF NOT EXISTS msg_conv ON messages (conversation_id);
CREATE TABLE IF NOT EXISTS writes (
  idempotency_key TEXT PRIMARY KEY, conversation_id TEXT, action TEXT, payload TEXT,
  status TEXT, tries INTEGER DEFAULT 0, error TEXT, created_at REAL, updated_at REAL);
CREATE TABLE IF NOT EXISTS timeline_events (
  id INTEGER PRIMARY KEY, conversation_id TEXT, awb TEXT, kind TEXT, detail TEXT, created_at REAL);
CREATE INDEX IF NOT EXISTS event_conv ON timeline_events (conversation_id);
CREATE TABLE IF NOT EXISTS opt_outs (customer_hash TEXT PRIMARY KEY, awb TEXT, created_at REAL);
CREATE TABLE IF NOT EXISTS llm_calls (
  id INTEGER PRIMARY KEY, conversation_id TEXT, model TEXT, input_tokens INTEGER,
  output_tokens INTEGER, cost_inr REAL, created_at REAL);
CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT);
"""

# Columns holding JSON: turned into text on the way in and back into dicts on the way out.
JSON_COLUMNS = ("draft", "ndr", "payload", "detail")


def _row(row) -> dict | None:
    if row is None:
        return None
    data = dict(row)
    for column in JSON_COLUMNS:
        if data.get(column):
            data[column] = json.loads(data[column])
    return data


def _value(value):
    return json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else value


class Store:
    def __init__(self, path: str = ":memory:", clock=time.time):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")  # a crash can't leave a half-written file
        self.db.executescript(SCHEMA)
        self.lock = threading.RLock()
        self.clock = clock

    def query(self, sql: str, args=()) -> list:
        with self.lock:
            return [_row(r) for r in self.db.execute(sql, args).fetchall()]

    def one(self, sql: str, args=()) -> dict | None:
        rows = self.query(sql, args)
        return rows[0] if rows else None

    def run(self, sql: str, args=()) -> int:
        """Run a change and return how many rows it touched."""
        with self.lock:
            return self.db.execute(sql, args).rowcount

    def _insert(self, table: str, row: dict) -> None:
        # Table and column names come from our own code, never from a request.
        self.run(f"INSERT INTO {table} ({','.join(row)}) VALUES ({','.join('?' * len(row))})",
                 [_value(v) for v in row.values()])

    # ---- conversations and messages -----------------------------------------

    def create_conversation(self, **fields) -> dict:
        # A random id, because the chat link is all a customer needs to open the chat.
        conv = {"id": uuid.uuid4().hex, "created_at": self.clock(), **fields}
        self._insert("conversations", conv)
        return self.get(conv["id"])

    def get(self, conv_id: str) -> dict | None:
        return self.one("SELECT * FROM conversations WHERE id = ?", [conv_id])

    def update(self, conv_id: str, **fields) -> None:
        self.run(f"UPDATE conversations SET {','.join(f'{f} = ?' for f in fields)} WHERE id = ?",
                 [*(_value(v) for v in fields.values()), conv_id])
        if "state" in fields:
            log.info("state=%s conv=%s", fields["state"], conv_id)

    def latest_for_ndr(self, tenant: str, ndr_id: str) -> dict | None:
        return self.one("SELECT * FROM conversations WHERE tenant = ? AND ndr_id = ? "
                        "ORDER BY created_at DESC, rowid DESC LIMIT 1", [tenant, ndr_id])

    def add_message(self, conv_id: str, direction: str, text: str) -> None:
        self._insert("messages", {"conversation_id": conv_id, "direction": direction,
                                  "text": text, "created_at": self.clock()})
        log.info("message %s, %d characters, conv=%s", direction, len(text), conv_id)  # never the text itself

    def messages(self, conv_id: str) -> list:
        return self.query("SELECT * FROM messages WHERE conversation_id = ? ORDER BY id", [conv_id])

    # ---- timeline -------------------------------------------------------------

    def add_event(self, conv: dict, kind: str, detail: dict | None = None) -> None:
        self._insert("timeline_events", {"conversation_id": conv["id"], "awb": conv["awb"],
                                         "kind": kind, "detail": detail or {},
                                         "created_at": self.clock()})
        safe = " ".join(f"{k}={v}" for k, v in (detail or {}).items() if k in SAFE_DETAILS)
        level = logging.WARNING if kind in ("write_failed", "write_rejected", "message_blocked") else logging.INFO
        log.log(level, "event=%s %s awb=%s conv=%s", kind, safe or "-", conv["awb"], conv["id"])

    def events(self, conv_id: str) -> list:
        return self.query("SELECT * FROM timeline_events WHERE conversation_id = ? ORDER BY id",
                          [conv_id])

    # ---- writes ---------------------------------------------------------------

    def begin_write(self, key: str, conv_id: str, action: str, payload: dict) -> dict:
        """Record a write BEFORE calling the TMS. Returns the one row for this key.

        If the row already exists it comes back unchanged, so the caller can see
        that the same write is already confirmed and must not be sent again.
        """
        now = self.clock()
        self.run("INSERT OR IGNORE INTO writes (idempotency_key, conversation_id, action, payload,"
                 " status, created_at, updated_at) VALUES (?,?,?,?,'pending',?,?)",
                 [key, conv_id, action, _value(payload), now, now])
        return self.one("SELECT * FROM writes WHERE idempotency_key = ?", [key])

    def update_write(self, key: str, **fields) -> None:
        fields["updated_at"] = self.clock()
        self.run(f"UPDATE writes SET {','.join(f'{f} = ?' for f in fields)} "
                 "WHERE idempotency_key = ?", [*(_value(v) for v in fields.values()), key])

    def writes(self, conv_id: str) -> list:
        return self.query("SELECT * FROM writes WHERE conversation_id = ? ORDER BY created_at",
                          [conv_id])

    # ---- opt-outs, LLM cost, checkpoint ---------------------------------------

    def add_opt_out(self, customer_hash: str, awb: str) -> None:
        self.run("INSERT OR IGNORE INTO opt_outs VALUES (?,?,?)", [customer_hash, awb, self.clock()])

    def is_opted_out(self, customer_hash: str) -> bool:
        return self.one("SELECT 1 AS x FROM opt_outs WHERE customer_hash = ?",
                        [customer_hash]) is not None

    def add_llm_call(self, conv_id: str, model: str, tokens_in: int, tokens_out: int,
                     cost_inr: float) -> None:
        self._insert("llm_calls", {"conversation_id": conv_id, "model": model,
                                   "input_tokens": tokens_in, "output_tokens": tokens_out,
                                   "cost_inr": cost_inr, "created_at": self.clock()})

    def get_kv(self, key: str, default: str = "") -> str:
        row = self.one("SELECT value FROM kv WHERE key = ?", [key])
        return row["value"] if row else default

    def set_kv(self, key: str, value) -> None:
        self.run("INSERT OR REPLACE INTO kv VALUES (?,?)", [key, str(value)])
