import re
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_session, session_scope
from app.models import Job
from app.schemas import is_valid_language
from app.services import estimate as estimate_service
from app.services import pipeline, youtube
from app.services.progress import estimate_remaining_seconds, format_eta
from app.templating import templates

router = APIRouter()

_PDF_SIZES = ("small", "medium", "large")


def _redirect_to_job(request: Request, job_id: str) -> Response:
    if request.headers.get("HX-Request"):
        return Response(status_code=200, headers={"HX-Redirect": f"/jobs/{job_id}"})
    return RedirectResponse(url=f"/jobs/{job_id}", status_code=303)


@router.get("/jobs/action-button", response_class=HTMLResponse)
def action_button(request: Request):
    return templates.TemplateResponse(request, "partials/job_action_button.html", {})


@router.post("/jobs/estimate", response_class=HTMLResponse)
def estimate_job(
    request: Request,
    youtube_url: str = Form(...),
    source_language: str = Form(...),
    target_language: str = Form(...),
):
    youtube_url = youtube_url.strip()

    if not youtube.is_youtube_url(youtube_url):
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

    try:
        duration_seconds, _title = youtube.get_duration_seconds(youtube_url)
    except Exception:
        return templates.TemplateResponse(
            request,
            "partials/form_error.html",
            {"message": "Could not read that video. Check the URL and try again."},
            status_code=422,
        )

    if duration_seconds <= 0:
        return templates.TemplateResponse(
            request,
            "partials/form_error.html",
            {"message": "Could not determine the video's duration."},
            status_code=422,
        )

    result = estimate_service.estimate_job(duration_seconds, settings.chunk_seconds, settings.translation_batch_size)
    return templates.TemplateResponse(
        request,
        "partials/job_estimate.html",
        {
            "time_text": estimate_service.format_estimate_duration(result.seconds),
            "cost_text": f"${result.cost_usd:.2f}",
        },
    )


@router.post("/jobs")
def create_job(
    request: Request,
    background_tasks: BackgroundTasks,
    youtube_url: str = Form(...),
    source_language: str = Form(...),
    target_language: str = Form(...),
):
    youtube_url = youtube_url.strip()

    if not youtube.is_youtube_url(youtube_url):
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

    job_id = str(uuid.uuid4())
    with session_scope() as session:
        session.add(
            Job(
                id=job_id,
                youtube_url=youtube_url,
                source_language=source_language,
                target_language=target_language,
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


@router.get("/jobs/{job_id}/download/{size}")
def download_pdf(job_id: str, size: str, session: Session = Depends(get_session)):
    if size not in _PDF_SIZES:
        raise HTTPException(status_code=404, detail="Invalid size")

    job = session.get(Job, job_id)
    if job is None or job.status != "done":
        raise HTTPException(status_code=404, detail="PDF not ready")

    relative_path = {"small": job.pdf_small_path, "medium": job.pdf_medium_path, "large": job.pdf_large_path}[size]
    if not relative_path:
        raise HTTPException(status_code=404, detail="PDF not ready")

    full_path = settings.storage_dir / relative_path
    if not full_path.exists():
        raise HTTPException(status_code=404, detail="PDF file missing")

    safe_title = re.sub(r"[^\w\- ]", "_", job.video_title or "transcript").strip() or "transcript"
    return FileResponse(full_path, media_type="application/pdf", filename=f"{safe_title}_{size}.pdf")
