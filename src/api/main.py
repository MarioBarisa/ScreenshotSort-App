from fastapi import  FastAPI, HTTPException
from contextlib import asynccontextmanager
from pydantic import BaseModel, Field
from db import create_job, get_job, init_db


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

@app.post("/jobs", status_code=200)
def post_job(body: JobCreate):
    return {"id": create_job(body.source_folder)}

@app.get("/jobs/{job_id}")
def read_job(job_id: int):
    job= get_job(job_id)
    if job is None:
        raise  HTTPException(status_code=404, detail="Job not found")
    else:
        return job
