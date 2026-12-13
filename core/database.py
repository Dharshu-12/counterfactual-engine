"""SQLite access. One small table now; later phases add more tables here."""
import sqlite3
from contextlib import contextmanager

from core.config import DATA_DIR, DB_PATH


@contextmanager
def get_connection():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    """Create tables if they do not exist. Safe to call on every start."""
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS analysis_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                stage TEXT NOT NULL,
                dataset_name TEXT,
                summary TEXT
            )
            """
        )


def log_analysis(stage: str, dataset_name: str | None, summary: str) -> None:
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO analysis_history (stage, dataset_name, summary) VALUES (?, ?, ?)",
            (stage, dataset_name, summary),
        )


def fetch_history(limit: int = 200) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, created_at, stage, dataset_name, summary "
            "FROM analysis_history ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]
