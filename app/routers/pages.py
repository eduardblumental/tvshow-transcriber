from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Job
from app.schemas import FONT_SIZES, LANGUAGES
from app.services.progress import estimate_remaining_seconds, format_eta
from app.templating import templates

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(request, "index.html", {"languages": LANGUAGES, "font_sizes": FONT_SIZES})


@router.get("/jobs/{job_id}", response_class=HTMLResponse)
def job_page(request: Request, job_id: str, session: Session = Depends(get_session)):
    job = session.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    eta_text = format_eta(estimate_remaining_seconds(job))
    return templates.TemplateResponse(request, "job.html", {"job": job, "eta_text": eta_text})
