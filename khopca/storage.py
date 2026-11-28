import json
import re
import secrets
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path

SESSION_TTL = 30 * 60
TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")
SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    version TEXT NOT NULL,
    dataset TEXT NOT NULL,
    last_activity REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS session_activity ON sessions(last_activity);
CREATE TABLE IF NOT EXISTS decisions (
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    transaction_id TEXT NOT NULL,
    order_id TEXT,
    action TEXT NOT NULL,
    PRIMARY KEY(session_id, transaction_id),
    UNIQUE(session_id, order_id),
    CHECK (
        (action = 'confirm' AND order_id IS NOT NULL) OR
        (action = 'defer' AND order_id IS NULL)
    )
);
"""


class DecisionError(ValueError):
    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.status = status


def initialize(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=5)) as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.executescript(SCHEMA)


@contextmanager
def _write(path: Path):
    with closing(sqlite3.connect(path, timeout=5)) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        with connection:
            connection.execute("BEGIN IMMEDIATE")
            yield connection


def _find(connection, session_id):
    if not session_id or not TOKEN.fullmatch(session_id):
        return None
    return connection.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()


def _prune(connection, now):
    connection.execute("DELETE FROM sessions WHERE last_activity <= ?", (now - SESSION_TTL,))


def _check_version(row, expected_version: str | None) -> None:
    actual_version = row["version"] if row is not None else None
    if actual_version != expected_version:
        raise DecisionError("Ca đã thay đổi hoặc hết hạn. Hãy xem lại trước khi thử lại.", 409)


def purge_expired(path: Path) -> None:
    with _write(path) as connection:
        _prune(connection, time.time())


def empty_state():
    return {
        "version": None, "orders": [], "transactions": [], "matches": [],
        "decisions": [], "model_available": True, "sample": None,
    }


def _snapshot(connection, row):
    state = json.loads(row["dataset"])
    state["version"] = row["version"]
    state["decisions"] = [dict(decision) for decision in connection.execute(
        "SELECT transaction_id, order_id, action FROM decisions WHERE session_id = ? ORDER BY transaction_id",
        (row["id"],),
    )]
    allocated = {d["order_id"]: d["transaction_id"] for d in state["decisions"] if d["order_id"] is not None}
    for match in state["matches"]:
        tx = match["transaction_id"]
        candidates = match["candidates"]
        available = [
            candidate for candidate in candidates
            if allocated.get(candidate["order_id"], tx) == tx
        ]
        if len(available) != len(candidates):
            match["candidates"] = available
            if candidates[0] not in available:
                match["status"] = "review"
                match["reason_code"] = "competing_transactions"
    return state


def read_state(path: Path, session_id: str | None) -> dict:
    now = time.time()
    with _write(path) as connection:
        _prune(connection, now)
        row = _find(connection, session_id)
        if row is None:
            return empty_state()
        connection.execute("UPDATE sessions SET last_activity = ? WHERE id = ?", (now, session_id))
        return _snapshot(connection, row)


def store_import(path: Path, session_id: str | None, dataset: dict, *,
                 expected_version: str | None, preserve_existing: bool = False) -> tuple[str, dict]:
    now = time.time()
    with _write(path) as connection:
        _prune(connection, now)
        current = _find(connection, session_id)
        _check_version(current, expected_version)
        if current and preserve_existing:
            raise DecisionError("AI đang gián đoạn. Ca hiện tại vẫn được lưu. Vui lòng thử nhập lại sau.", 503)
        session_id = current["id"] if current else secrets.token_urlsafe(32)
        version = secrets.token_urlsafe(18)
        payload = json.dumps(dataset, ensure_ascii=False)
        connection.execute(
            """INSERT INTO sessions(id, version, dataset, last_activity) VALUES (?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET version=excluded.version, dataset=excluded.dataset,
            last_activity=excluded.last_activity""", (session_id, version, payload, now)
        )
        connection.execute("DELETE FROM decisions WHERE session_id = ?", (session_id,))
        return session_id, _snapshot(connection, _find(connection, session_id))


def apply_decision(path: Path, session_id: str | None, version: str,
                   transaction_id: str, order_id: str | None, action: str,
                   expected_action: str | None = None) -> dict:
    now = time.time()
    with _write(path) as connection:
        _prune(connection, now)
        row = _find(connection, session_id)
        # Decisions on independent rows can commute within the same imported shift.
        if row is None or row["version"].partition(".")[0] != version.partition(".")[0]:
            raise DecisionError("Ca đã thay đổi hoặc hết hạn. Hãy xem lại trước khi thử lại.", 409)
        state = json.loads(row["dataset"])
        tx = next((item for item in state["transactions"] if item["transaction_id"] == transaction_id), None)
        if tx is None:
            raise DecisionError("Không tìm thấy dòng giao dịch trong ca.")
        current = _find_decision(connection, session_id, transaction_id)
        previous = (current["action"], current["order_id"]) if current else None
        if action == "undo":
            if current and (current["action"], current["order_id"]) != (expected_action, order_id):
                raise DecisionError("Quyết định trên dòng này đã thay đổi. Hãy kiểm tra lại cặp ghép.", 409)
            connection.execute("DELETE FROM decisions WHERE session_id=? AND transaction_id=?", (session_id, transaction_id))
            new_decision = None
        else:
            order_id = _validate_action(current, state, tx, order_id, action)
            try:
                connection.execute(
                    """INSERT INTO decisions(session_id, transaction_id, order_id, action) VALUES (?, ?, ?, ?)
                    ON CONFLICT(session_id, transaction_id) DO UPDATE SET
                    order_id=excluded.order_id, action=excluded.action""",
                    (session_id, transaction_id, order_id, action),
                )
            except sqlite3.IntegrityError as exc:
                raise DecisionError("Đơn này đã được ghép với một khoản thu khác.", 409) from exc
            new_decision = (action, order_id)
        next_version = row["version"]
        if new_decision != previous:
            dataset_id, _, revision = next_version.partition(".")
            next_version = f"{dataset_id}.{int(revision or 0) + 1}"
        connection.execute("UPDATE sessions SET version=?, last_activity=? WHERE id=?", (next_version, now, session_id))
        return _snapshot(connection, _find(connection, session_id))


def _find_decision(connection, session_id, transaction_id):
    return connection.execute(
        "SELECT order_id, action FROM decisions WHERE session_id=? AND transaction_id=?",
        (session_id, transaction_id),
    ).fetchone()


def _validate_action(existing, state, tx, order_id, action):
    if existing and existing["action"] == "confirm" and (action != "confirm" or existing["order_id"] != order_id):
        raise DecisionError("Hãy hoàn tác xác nhận hiện có trước khi xử lý lại khoản thu.", 409)
    if action == "defer":
        return None
    order = next((item for item in state["orders"] if item["order_id"] == order_id), None)
    if order is None:
        raise DecisionError("Không tìm thấy đơn hàng trong ca.")
    if tx["direction"] != "credit" or tx["amount_vnd"] != order["amount_vnd"]:
        raise DecisionError("Chỉ ghép khoản tiền vào có số tiền đúng bằng tổng đơn.")
    return order_id


def delete_state(path: Path, session_id: str | None, expected_version: str | None) -> None:
    with _write(path) as connection:
        _prune(connection, time.time())
        current = _find(connection, session_id)
        _check_version(current, expected_version)
        if current:
            connection.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
