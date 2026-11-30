"""Persist completed network lookups so a workbook can be run again after interruption."""

import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path


DEFAULT_PATH = Path("user_data") / "lookup_cache.sqlite3"


@contextmanager
def open_lookup_cache(path=DEFAULT_PATH):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with closing(sqlite3.connect(path, timeout=10)) as connection:
            yield LookupCache(connection)
    except sqlite3.Error as error:
        raise OSError(f"无法访问查询缓存 {path}：{error}") from error


class LookupCache:
    def __init__(self, connection):
        self.connection = connection
        self.connection.execute("""
            CREATE TABLE IF NOT EXISTS lookups (
                source TEXT NOT NULL, lookup_key TEXT NOT NULL, source_url TEXT NOT NULL,
                checked_at TEXT NOT NULL, status TEXT NOT NULL, result TEXT NOT NULL,
                PRIMARY KEY (source, lookup_key)
            )
        """)

    def get(self, source, key):
        row = self.connection.execute(
            "SELECT result FROM lookups WHERE source = ? AND lookup_key = ? AND status = 'confirmed'",
            (source, key),
        ).fetchone()
        return json.loads(row[0]) if row else None

    def record(self, source, key, url, result, *, confirmed):
        with self.connection:
            self.connection.execute("""
                INSERT INTO lookups (source, lookup_key, source_url, checked_at, status, result)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT (source, lookup_key) DO UPDATE SET
                    source_url = excluded.source_url, checked_at = excluded.checked_at,
                    status = excluded.status, result = excluded.result
                WHERE excluded.status = 'confirmed' OR lookups.status <> 'confirmed'
            """, (source, key, url, datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  "confirmed" if confirmed else "retry", json.dumps(result, ensure_ascii=False)))
