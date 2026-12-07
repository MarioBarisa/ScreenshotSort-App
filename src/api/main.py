import sqlite3
import sys
from pathlib import Path

from fastapi import  FastAPI, HTTPException
from contextlib import asynccontextmanager, closing
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from api.db import create_job, get_job, init_db, DB_PATH
from scanner.scanner import scan_images

# 🌐 Server at http://127.0.0.1:8000
# Svagger Documentation at http://127.0.0.1:8000/docs
#to start be in /api and run uvicorn main:app --reload

INPUT_ROOT = (Path(__file__).resolve().parents[2]/"input").resolve()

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
    with closing (sqlite3.connect(DB_PATH)) as conn:
        images = conn.execute(
        "SELECT * FROM job_images WHERE job_id=?",(job_id,),).fetchall()
        return images

