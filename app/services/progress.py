from datetime import datetime, timezone

from app.models import Job


def estimate_remaining_seconds(job: Job) -> int | None:
    if job.status in Job.TERMINAL_STATUSES:
        return None
    if job.progress_percent <= 0:
        return None

    created_at = job.created_at
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)

    elapsed = (datetime.now(timezone.utc) - created_at).total_seconds()
    if elapsed <= 0:
        return None

    total_estimate = elapsed / (job.progress_percent / 100)
    return max(0, round(total_estimate - elapsed))


def format_eta(seconds: int | None) -> str | None:
    if seconds is None:
        return None
    if seconds < 60:
        return "Less than a minute left"
    minutes = round(seconds / 60)
    if minutes <= 1:
        return "About 1 minute left"
    return f"About {minutes} minutes left"
