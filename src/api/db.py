import sqlite3
from contextlib import closing
from pathlib import Path

from torch.compiler.config import job_id

DB_PATH=Path(__file__).resolve().with_name("screenshotsort.db")


def init_db():
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute("""
                    CREATE TABLE IF NOT EXISTS jobs (
                        id INTEGER PRIMARY KEY,
                        source_folder TEXT NOT NULL,
                        status TEXT NOT NULL DEFAULT 'pending'
                    )
                """)
        print("DB initialised.")
        conn.commit()

def create_job(source_folder: str):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        cursor =conn.execute("INSERT INTO jobs  (source_folder) VALUES (?)",
                             (source_folder,),)
        conn.commit()
        return cursor.lastrowid

def get_job(job_id: int):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT id, source_folder, status FROM jobs WHERE id=?",
            (job_id,),
        ).fetchone()
        return dict(row) if row is not None else None