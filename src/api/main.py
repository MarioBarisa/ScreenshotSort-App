import sqlite3
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC_DIR / "ml"))
sys.path.insert(0, str(SRC_DIR))

import joblib
from fastapi import  FastAPI, HTTPException
from contextlib import asynccontextmanager, closing
from pydantic import BaseModel, Field
from ml.predict import predict_image

classifier = joblib.load(SRC_DIR / "ml" / "classifier.joblib")



from api.db import create_job, get_job, init_db, DB_PATH
from scanner.scanner import scan_images

# 🌐 Server at http://127.0.0.1:8000
# Svagger Documentation at http://127.0.0.1:8000/docs
#to start be in /api and run uvicorn main:app --reload

INPUT_ROOT = (Path(__file__).resolve().parents[2]/"input").resolve()

def process_job(job_id: int):
    job = get_job(job_id)

    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    with closing(sqlite3.connect(DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row

        images = conn.execute(
            """
            SELECT *
            FROM job_images
            WHERE job_id = ? AND status = 'pending'
            """,
            (job_id,),
        ).fetchall()

        for image in images:
            image_path = INPUT_ROOT / job["source_folder"] / image["relative_path"]

            try:
                game, probability = predict_image(image_path, classifier)

                conn.execute(
                    """
                    UPDATE job_images
                    SET prediction = ?,
                        prediction_percent = ?,
                        status = 'completed',
                        error = NULL
                    WHERE job_id = ? AND image_id = ?
                    """,
                    (
                        game,
                        f"{probability * 100:.2f}%",
                        job_id,
                        image["image_id"],
                    ),
                )
            except (OSError, ValueError) as exc:
                conn.execute(
                    """
                    UPDATE job_images
                    SET status = 'error', error = ?
                    WHERE job_id = ? AND image_id = ?
                    """,
                    (str(exc), job_id, image["image_id"]),
                )

            conn.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(lifespan=lifespan)

class JobCreate(BaseModel):
    source_folder: str = Field(min_length=1)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/jobs", status_code=201)
def post_job(body: JobCreate):
    source = Path(body.source_folder)
    if source.is_absolute():
        raise HTTPException(status_code=400, detail="Use a relative folder path")
    try:
        folder = (INPUT_ROOT / source).resolve()
        relative_folder = folder.relative_to(INPUT_ROOT)
    except (OSError, RuntimeError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid folder path") from None

    if not folder.is_dir():
        raise HTTPException(status_code=404, detail="Folder not found")

    images = scan_images(folder)
    job_id = create_job(relative_folder.as_posix(), images)

    return {
        "id": job_id,
        "total": len(images),
        "scan_errors": sum("error" in info for info in images.values())
    }

@app.get("/jobs/{job_id}")
def read_job(job_id: int):
    job= get_job(job_id)
    if job is None:
        raise  HTTPException(status_code=404, detail="Job not found")
    else:
        return job

@app.get("/jobs/{job_id}/images")
def send_images(job_id: int):
    job = get_job(job_id)
    if job is None:
            raise HTTPException(status_code=404, detail="Job not found")
    with closing (sqlite3.connect(DB_PATH)) as conn:
        conn.row_factory =sqlite3.Row
        images = conn.execute(
        "SELECT * FROM job_images WHERE job_id=?",(job_id,),).fetchall()
        return [dict(image) for image in images]

@app.post("/jobs/{job_id}/process")
def start_job_processing(job_id: int):
    if get_job(job_id) is None:
        raise HTTPException(status_code=404, detail="Job not found")

    with closing(sqlite3.connect(DB_PATH)) as conn:
        cursor = conn.execute(
            """
            UPDATE jobs
            SET status = 'processing'
            WHERE id = ? AND status = 'pending'
            """,
            (job_id,),
        )
        conn.commit()

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=409,
                detail="Job has already been started",
            )

    try:
        process_job(job_id)
    except Exception:
        with closing(sqlite3.connect(DB_PATH)) as conn:
            conn.execute(
                "UPDATE jobs SET status = 'error' WHERE id = ?",
                (job_id,),
            )
            conn.commit()
        raise

    with closing(sqlite3.connect(DB_PATH)) as conn:
        error_count = conn.execute(
            """
            SELECT COUNT(*)
            FROM job_images
            WHERE job_id = ? AND status IN ('error', 'scan_error')
            """,
            (job_id,),
        ).fetchone()[0]

        status = "completed_with_errors" if error_count else "completed"

        conn.execute(
            "UPDATE jobs SET status = ? WHERE id = ?",
            (status, job_id),
        )
        conn.commit()

    return {"job_id": job_id, "status": status}

