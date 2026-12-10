"""Lightweight SQLite persistence for aggregate telemetry, Stripe fulfillment, and Pro keys.

Zero confidential contract text or customer PII is ever stored.
"""

from __future__ import annotations

from contextlib import contextmanager
import hashlib
import logging
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import time
from typing import Any, Iterator

_LOCK = threading.RLock()
_DEFAULT_DB = Path(tempfile.gettempdir()) / "clauseguard_state.sqlite3"
_DB_PATH_OVERRIDE: Path | None = None
_INITIALIZED_PATHS: set[Path] = set()


def get_db_path() -> Path:
    """Resolve active SQLite database path."""
    if _DB_PATH_OVERRIDE is not None:
        return _DB_PATH_OVERRIDE
    env_path = os.environ.get("CLAUSEGUARD_DB_PATH", "").strip()
    if env_path:
        return Path(env_path)
    return _DEFAULT_DB


def has_explicit_persistent_db_path() -> bool:
    """Return True when CLAUSEGUARD_DB_PATH (or test override) is explicitly configured outside /tmp."""
    if _DB_PATH_OVERRIDE is not None:
        return True
    env_path = os.environ.get("CLAUSEGUARD_DB_PATH", "").strip()
    if not env_path:
        return False
    tmp_root = Path(tempfile.gettempdir()).resolve()
    try:
        resolved = Path(env_path).resolve()
        return resolved != tmp_root and tmp_root not in resolved.parents
    except OSError:
        return False


@contextmanager
def _open_conn(*, isolation_level: str | None = "") -> Iterator[sqlite3.Connection]:
    """Open a SQLite connection, commit/rollback on exit, and ALWAYS close the handle."""
    path = get_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    is_new = not path.exists()
    conn = sqlite3.connect(
        str(path),
        timeout=5.0,
        check_same_thread=False,
        isolation_level=isolation_level,
    )
    if is_new:
        try:
            os.chmod(path, 0o600)
        except OSError as exc:
            logging.getLogger(__name__).warning("Could not chmod 0600 on %s: %s", path, exc)
    try:
        if isolation_level is None:
            yield conn
        else:
            with conn:
                yield conn
    finally:
        conn.close()


def init_db() -> None:
    """Ensure required operational tables and indexes exist (cached once per DB path)."""
    with _LOCK:
        path = get_db_path().resolve()
        if path in _INITIALIZED_PATHS and path.exists():
            return
        with _open_conn() as conn:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS analytics_kv (
                    namespace TEXT NOT NULL,
                    key TEXT NOT NULL,
                    count INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (namespace, key)
                );
                CREATE TABLE IF NOT EXISTS stripe_sessions (
                    session_id TEXT PRIMARY KEY,
                    event_id TEXT UNIQUE NOT NULL,
                    payment_intent TEXT NOT NULL DEFAULT '',
                    key_hash TEXT NOT NULL,
                    api_key TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    claimed INTEGER NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS pro_keys (
                    key_hash TEXT PRIMARY KEY,
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at REAL NOT NULL
                );
                """
            )
            cols = {str(r[1]) for r in conn.execute("PRAGMA table_info(stripe_sessions)").fetchall()}
            if "payment_intent" not in cols:
                conn.execute("ALTER TABLE stripe_sessions ADD COLUMN payment_intent TEXT NOT NULL DEFAULT ''")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_stripe_sessions_pi ON stripe_sessions(payment_intent)"
            )
        _INITIALIZED_PATHS.add(path)


def configure_db_for_tests(path: Path | None) -> None:
    """Override SQLite DB path in tests and reset initialization cache."""
    global _DB_PATH_OVERRIDE
    with _LOCK:
        _DB_PATH_OVERRIDE = path
        _INITIALIZED_PATHS.clear()
        if path is not None:
            init_db()


def hash_api_key(key: str) -> str:
    """Return SHA-256 hex digest of an API key."""
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def increment_metrics(updates: list[tuple[str, str, int]]) -> None:
    """Atomically increment multiple aggregate counters in a single SQLite transaction."""
    if not updates:
        return
    with _LOCK:
        init_db()
        with _open_conn() as conn:
            conn.executemany(
                """
                INSERT INTO analytics_kv (namespace, key, count)
                VALUES (?, ?, ?)
                ON CONFLICT(namespace, key) DO UPDATE SET count = count + excluded.count
                """,
                [(ns, k, int(d)) for ns, k, d in updates],
            )


def load_all_metrics() -> dict[str, dict[str, int]]:
    """Load all persisted counters grouped by namespace in a single SQLite connection."""
    with _LOCK:
        init_db()
        with _open_conn() as conn:
            rows = conn.execute("SELECT namespace, key, count FROM analytics_kv").fetchall()
    grouped: dict[str, dict[str, int]] = {}
    for ns, key, cnt in rows:
        grouped.setdefault(str(ns), {})[str(key)] = int(cnt)
    return grouped


def record_paid_stripe_session(
    *,
    session_id: str,
    event_id: str,
    api_key: str,
    payment_intent: str = "",
) -> bool:
    """Persist a verified paid Stripe checkout session idempotently.

    Returns True if newly recorded, False if event_id or session_id was already processed.
    """
    now = time.time()
    kh = hash_api_key(api_key)
    pi = (payment_intent or "").strip()
    with _LOCK:
        init_db()
        with _open_conn() as conn:
            cur = conn.execute(
                """
                INSERT OR IGNORE INTO stripe_sessions
                    (session_id, event_id, payment_intent, key_hash, api_key, status, claimed, created_at)
                VALUES (?, ?, ?, ?, ?, 'active', 0, ?)
                """,
                (session_id, event_id, pi, kh, api_key, now),
            )
            if cur.rowcount == 0:
                return False
            conn.execute(
                """
                INSERT OR REPLACE INTO pro_keys (key_hash, status, created_at)
                VALUES (?, 'active', ?)
                """,
                (kh, now),
            )
            return True


def get_session_claim_status(session_id: str) -> str:
    """Read-only status check for GET /checkout/success (safe against browser prefetch/reload)."""
    with _LOCK:
        init_db()
        with _open_conn() as conn:
            row = conn.execute(
                "SELECT status, claimed FROM stripe_sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
    if row is None:
        return "pending"
    status, claimed = str(row[0]), int(row[1])
    if status != "active":
        return "revoked"
    return "already_claimed" if claimed else "ready"


def claim_session_key_once(session_id: str) -> dict[str, Any]:
    """Atomically claim a paid Stripe session's API key exactly once (cross-process safe via BEGIN IMMEDIATE)."""
    with _LOCK:
        init_db()
        with _open_conn(isolation_level=None) as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT api_key, status, claimed FROM stripe_sessions WHERE session_id = ?",
                    (session_id,),
                ).fetchone()
                if row is None:
                    conn.execute("ROLLBACK")
                    return {"state": "pending"}
                api_key, status, claimed = str(row[0]), str(row[1]), int(row[2])
                if status != "active":
                    conn.execute("ROLLBACK")
                    return {"state": "revoked"}
                if claimed or not api_key:
                    conn.execute("ROLLBACK")
                    return {"state": "already_claimed"}
                cur = conn.execute(
                    """
                    UPDATE stripe_sessions
                    SET claimed = 1, api_key = ''
                    WHERE session_id = ? AND status = 'active' AND claimed = 0
                    """,
                    (session_id,),
                )
                if cur.rowcount != 1:
                    conn.execute("ROLLBACK")
                    return {"state": "already_claimed"}
                conn.execute("COMMIT")
                return {"state": "claimed", "api_key": api_key}
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise


def revoke_stripe_session(*, session_id: str = "", payment_intent: str = "") -> bool:
    """Revoke a Stripe session and its issued Pro API key by session_id or payment_intent."""
    sid = (session_id or "").strip()
    pi = (payment_intent or "").strip()
    if not sid and not pi:
        return False
    with _LOCK:
        init_db()
        with _open_conn() as conn:
            rows = conn.execute(
                """
                SELECT session_id, key_hash FROM stripe_sessions
                WHERE (? != '' AND session_id = ?) OR (? != '' AND payment_intent = ?)
                """,
                (sid, sid, pi, pi),
            ).fetchall()
            if not rows:
                return False
            for matched_sid, kh in rows:
                conn.execute(
                    "UPDATE stripe_sessions SET status = 'revoked', api_key = '' WHERE session_id = ?",
                    (str(matched_sid),),
                )
                conn.execute(
                    "UPDATE pro_keys SET status = 'revoked' WHERE key_hash = ?",
                    (str(kh),),
                )
            return True


def get_persisted_key_status(api_key: str) -> str | None:
    """Return 'active', 'revoked', or None if key is not in persisted pro_keys."""
    kh = hash_api_key(api_key)
    with _LOCK:
        init_db()
        with _open_conn() as conn:
            row = conn.execute(
                "SELECT status FROM pro_keys WHERE key_hash = ?",
                (kh,),
            ).fetchone()
    return str(row[0]) if row else None
