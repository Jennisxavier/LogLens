"""SQLite storage for summary metadata only."""
import sqlite3
from flask import current_app, g


def get_db():
    """Open one connection on first use in this Flask request."""
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("""
            CREATE TABLE IF NOT EXISTS analysis_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                analyzed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
                total_entries INTEGER NOT NULL,
                info_count INTEGER NOT NULL,
                warning_count INTEGER NOT NULL,
                error_count INTEGER NOT NULL,
                debug_count INTEGER NOT NULL,
                skipped_lines INTEGER NOT NULL
            )
        """)
    return g.db


def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def save_analysis(filename, report):
    counts = report["counts"]
    # The connection context commits on success and rolls back on failure.
    with get_db() as db:
        db.execute("""
            INSERT INTO analysis_history
                (filename, total_entries, info_count, warning_count,
                 error_count, debug_count, skipped_lines)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (filename, report["total"], counts["INFO"], counts["WARNING"],
              counts["ERROR"], counts["DEBUG"], report["skipped"]))


def list_history():
    rows = get_db().execute("SELECT * FROM analysis_history ORDER BY id DESC")
    return [dict(row) for row in rows]


def delete_analysis(record_id):
    with get_db() as db:
        result = db.execute("DELETE FROM analysis_history WHERE id = ?", (record_id,))
        return result.rowcount == 1
