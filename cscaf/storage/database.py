from __future__ import annotations

import sqlite3
from pathlib import Path


class Database:
    def __init__(self, path: Path | str, read_only: bool = True):
        self.path = Path(path)
        self.read_only = read_only

    def connect(self) -> sqlite3.Connection:
        if self.read_only:
            return sqlite3.connect(f"file:{self.path.as_posix()}?mode=ro", uri=True)
        return sqlite3.connect(self.path)

    def create(self, schema: Path | str) -> bool:
        if self.path.exists():
            return False
        with sqlite3.connect(self.path) as connection:
            connection.executescript(Path(schema).read_text(encoding="utf-8"))
        return True

    def count_rows(self, table: str, run_id: str | None = None) -> int | None:
        with self.connect() as db:
            exists = db.execute("SELECT 1 FROM sqlite_master WHERE type IN ('table', 'view') AND name = ?",
                                (table,)).fetchone()
            if not exists:
                return None
            if run_id is None:
                return db.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            columns = {row[1] for row in db.execute(f'PRAGMA table_info("{table}")')}
            if "run_id" not in columns:
                raise ValueError(f"table {table} has no run_id column")
            return db.execute(f'SELECT COUNT(*) FROM "{table}" WHERE run_id = ?', (run_id,)).fetchone()[0]
