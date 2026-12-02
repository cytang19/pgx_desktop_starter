import sqlite3
from pathlib import Path
from datetime import datetime, timezone

class RunDatabase:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with self.connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    user_name TEXT NOT NULL,
                    sample_sheet TEXT NOT NULL,
                    output_dir TEXT NOT NULL,
                    pipeline_version TEXT NOT NULL,
                    status TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    finished_at TEXT,
                    exit_code INTEGER
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    event_time TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    detail TEXT
                )
            """)

    def connect(self):
        conn = sqlite3.connect(self.path, timeout=15)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn

    def add_run(self, run_id, user_name, sample_sheet, output_dir, pipeline_version):
        now = datetime.now(timezone.utc).isoformat()
        with self.connect() as conn:
            conn.execute(
                """INSERT INTO runs
                (run_id,user_name,sample_sheet,output_dir,pipeline_version,status,started_at)
                VALUES (?,?,?,?,?,?,?)""",
                (run_id, user_name, str(sample_sheet), str(output_dir),
                 pipeline_version, "RUNNING", now)
            )
            conn.execute(
                "INSERT INTO events(run_id,event_time,event_type,detail) VALUES(?,?,?,?)",
                (run_id, now, "SUBMITTED", "Analysis submitted")
            )

    def finish_run(self, run_id, status, exit_code):
        now = datetime.now(timezone.utc).isoformat()
        with self.connect() as conn:
            conn.execute(
                "UPDATE runs SET status=?, finished_at=?, exit_code=? WHERE run_id=?",
                (status, now, exit_code, run_id)
            )
            conn.execute(
                "INSERT INTO events(run_id,event_time,event_type,detail) VALUES(?,?,?,?)",
                (run_id, now, status, f"Exit code: {exit_code}")
            )

    def recent_runs(self, limit=50):
        with self.connect() as conn:
            return conn.execute(
                """SELECT run_id,user_name,status,started_at,output_dir
                   FROM runs ORDER BY started_at DESC LIMIT ?""",
                (limit,)
            ).fetchall()
