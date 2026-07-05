import re
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_session, session_scope
from app.models import Job
from app.schemas import is_valid_font_size, is_valid_language
from app.services import pipeline
from app.services.progress import estimate_remaining_seconds, format_eta
from app.services.youtube import is_youtube_url
from app.templating import templates

router = APIRouter()


def _redirect_to_job(request: Request, job_id: str) -> Response:
    if request.headers.get("HX-Request"):
        return Response(status_code=200, headers={"HX-Redirect": f"/jobs/{job_id}"})
    return RedirectResponse(url=f"/jobs/{job_id}", status_code=303)


@router.post("/jobs")
def create_job(
    request: Request,
    background_tasks: BackgroundTasks,
    youtube_url: str = Form(...),
    source_language: str = Form(...),
    target_language: str = Form(...),
    font_size: str = Form("small"),
):
    youtube_url = youtube_url.strip()

    if not is_youtube_url(youtube_url):
        return templates.TemplateResponse(
            request,
            "partials/form_error.html",
            {"message": "Please enter a valid YouTube URL."},
            status_code=422,
        )
    if not is_valid_language(source_language) or not is_valid_language(target_language):
        return templates.TemplateResponse(
            request,
            "partials/form_error.html",
            {"message": "Please choose valid source and target languages."},
            status_code=422,
        )
    if not is_valid_font_size(font_size):
        return templates.TemplateResponse(
            request,
            "partials/form_error.html",
            {"message": "Please choose a valid font size."},
            status_code=422,
        )

    job_id = str(uuid.uuid4())
    with session_scope() as session:
        session.add(
            Job(
                id=job_id,
                youtube_url=youtube_url,
                source_language=source_language,
                target_language=target_language,
                font_size=font_size,
            )
        )

    background_tasks.add_task(pipeline.run_job, job_id)

    return _redirect_to_job(request, job_id)


@router.get("/jobs/{job_id}/status", response_class=HTMLResponse)
def job_status(request: Request, job_id: str, session: Session = Depends(get_session)):
    job = session.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    eta_text = format_eta(estimate_remaining_seconds(job))
    return templates.TemplateResponse(request, "partials/job_status.html", {"job": job, "eta_text": eta_text})


@router.get("/jobs/{job_id}/download")
def download_pdf(job_id: str, session: Session = Depends(get_session)):
    job = session.get(Job, job_id)
    if job is None or job.status != "done" or not job.pdf_path:
        raise HTTPException(status_code=404, detail="PDF not ready")

    full_path = settings.storage_dir / job.pdf_path
    if not full_path.exists():
        raise HTTPException(status_code=404, detail="PDF file missing")

    safe_title = re.sub(r"[^\w\- ]", "_", job.video_title or "transcript").strip() or "transcript"
    return FileResponse(full_path, media_type="application/pdf", filename=f"{safe_title}.pdf")
