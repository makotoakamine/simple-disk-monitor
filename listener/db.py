"""SQLite-backed sample store for the listener."""

from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

_SCHEMA = """
CREATE TABLE IF NOT EXISTS samples (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    ts      TEXT    NOT NULL,
    mount   TEXT    NOT NULL,
    device  TEXT    NOT NULL,
    total   INTEGER NOT NULL,
    used    INTEGER NOT NULL,
    free    INTEGER NOT NULL,
    percent REAL    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_samples_ts ON samples(ts);
"""


class SampleDB:
    """Thread-safe wrapper around a SQLite connection per thread."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        # Ensure schema is created on the main thread's connection.
        self._conn().executescript(_SCHEMA)
        self._conn().commit()

    def _conn(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(str(self.path), check_same_thread=False)
            conn.row_factory = sqlite3.Row
            self._local.conn = conn
        return conn

    def insert(self, sample: dict) -> None:
        c = self._conn()
        c.execute(
            "INSERT INTO samples (ts, mount, device, total, used, free, percent) "
            "VALUES (:ts, :mount, :device, :total, :used, :free, :percent)",
            {
                "ts": sample["ts"],
                "mount": sample["mount"],
                "device": sample.get("device", sample["mount"]),
                "total": int(sample["total"]),
                "used": int(sample["used"]),
                "free": int(sample["free"]),
                "percent": float(sample["percent"]),
            },
        )
        c.commit()

    def recent(self, limit: int = 1000) -> list[dict]:
        rows = self._conn().execute(
            "SELECT ts, mount, device, total, used, free, percent "
            "FROM samples ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        rows = list(reversed(rows))  # chronological for plotting
        return [dict(r) for r in rows]

    def since(self, since_iso: Optional[str] = None, limit: int = 5000) -> list[dict]:
        if since_iso:
            rows = self._conn().execute(
                "SELECT ts, mount, device, total, used, free, percent "
                "FROM samples WHERE ts > ? ORDER BY ts ASC LIMIT ?",
                (since_iso, limit),
            ).fetchall()
        else:
            rows = self._conn().execute(
                "SELECT ts, mount, device, total, used, free, percent "
                "FROM samples ORDER BY ts ASC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def latest(self) -> Optional[dict]:
        row = self._conn().execute(
            "SELECT ts, mount, device, total, used, free, percent "
            "FROM samples ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return dict(row) if row else None