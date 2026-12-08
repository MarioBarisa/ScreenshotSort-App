import sqlite3
from contextlib import closing
from pathlib import Path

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

        conn.execute("""
        CREATE TABLE IF NOT EXISTS job_images(
        job_id INTEGER NOT NULL REFERENCES jobs(id),
            image_id TEXT NOT NULL,
            relative_path TEXT NOT NULL,
            status TEXT NOT NULL,
            error TEXT,
            prediction TEXT,
            prediction_percent TEXT,
            PRIMARY KEY(job_id, image_id))
                     """)
        conn.commit()

def create_job(source_folder: str, images: dict):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        cursor=conn.execute("INSERT INTO jobs(source_folder) VALUES (?)",
                            (source_folder,),)
        job_id=cursor.lastrowid

        rows=[]
        for relative_path, info in images.items():
            error=info.get("error")
            status= "scan_error" if error is not None else "pending"
            rows.append((job_id, info["id"], relative_path, status, error))  #job info
        conn.executemany(
            """
            INSERT INTO job_images (job_id, image_id, relative_path, status, error)
            VALUES(?,?,?,?,?)""",
            rows,
        )

        conn.commit()

    return job_id

def get_job(job_id: int):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT id, source_folder, status FROM jobs WHERE id=?",
            (job_id,),
        ).fetchone()
        return dict(row) if row is not None else None