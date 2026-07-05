import shutil

from openai import OpenAI

from app.config import settings
from app.db import session_scope
from app.models import Job
from app.services import chunking, pdf as pdf_service, transcription, translation, youtube


def _update(job_id: str, **fields) -> None:
    with session_scope() as session:
        job = session.get(Job, job_id)
        if job is None:
            return
        for key, value in fields.items():
            setattr(job, key, value)


def run_job(job_id: str) -> None:
    job_dir = settings.jobs_dir / job_id
    audio_dir = job_dir / "audio"

    with session_scope() as session:
        job = session.get(Job, job_id)
        if job is None:
            return
        youtube_url = job.youtube_url
        source_language = job.source_language
        target_language = job.target_language

    client = OpenAI(api_key=settings.openai_api_key)

    try:
        _update(
            job_id,
            status="downloading",
            progress_message="Downloading audio from YouTube",
            progress_percent=5,
        )
        audio_path, video_title = youtube.download_audio(youtube_url, audio_dir)
        _update(job_id, video_title=video_title)

        _update(
            job_id,
            status="transcribing",
            progress_message="Splitting audio into segments",
            progress_percent=10,
        )
        chunks = chunking.split_audio(
            audio_path, audio_dir / "chunks", settings.chunk_seconds, settings.max_chunk_bytes
        )

        def on_transcribe_progress(done: int, total: int) -> None:
            _update(
                job_id,
                progress_message=f"Transcribing segment {done}/{total}",
                progress_percent=10 + round(40 * done / total),
            )

        lines = transcription.transcribe_chunks(
            client,
            chunks,
            source_language,
            settings.transcription_model,
            on_progress=on_transcribe_progress,
        )

        if not lines:
            raise RuntimeError("No speech was detected in this video")

        _update(job_id, status="translating", progress_message="Translating lines", progress_percent=50)

        def on_translate_progress(done: int, total: int) -> None:
            _update(
                job_id,
                progress_message=f"Translating batch {done}/{total}",
                progress_percent=50 + round(40 * done / total),
            )

        translations = translation.translate_lines(
            client,
            lines,
            target_language,
            settings.translation_model,
            settings.translation_batch_size,
            on_progress=on_translate_progress,
        )

        _update(job_id, status="rendering", progress_message="Rendering PDFs", progress_percent=92)
        pdf_paths: dict[str, str] = {}
        for size in ("small", "medium", "large"):
            pdf_path = job_dir / f"output_{size}.pdf"
            pdf_service.render_pdf(video_title, source_language, target_language, size, lines, translations, pdf_path)
            pdf_paths[size] = str(pdf_path.relative_to(settings.storage_dir))

        _update(
            job_id,
            status="done",
            progress_message=None,
            progress_percent=100,
            pdf_small_path=pdf_paths["small"],
            pdf_medium_path=pdf_paths["medium"],
            pdf_large_path=pdf_paths["large"],
        )
    except Exception as exc:
        _update(job_id, status="failed", error_message=str(exc), progress_message=None)
    finally:
        if audio_dir.exists():
            shutil.rmtree(audio_dir, ignore_errors=True)
