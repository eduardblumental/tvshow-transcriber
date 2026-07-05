from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.db import init_db, session_scope
from app.models import Job
from app.routers import jobs, pages

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with session_scope() as session:
        stale_jobs = session.query(Job).filter(Job.status.in_(Job.NON_TERMINAL_STATUSES)).all()
        for job in stale_jobs:
            job.status = "failed"
            job.error_message = "Interrupted by server restart"
            job.progress_message = None
    yield


app = FastAPI(title="TV Show Transcriber", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.include_router(jobs.router)
app.include_router(pages.router)
