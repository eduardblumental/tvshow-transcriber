from dataclasses import dataclass

_WHISPER_COST_PER_MINUTE = 0.006
_ESTIMATED_TOKENS_PER_LINE = 40
_TRANSLATION_COST_PER_MILLION_TOKENS = 5.0
_SECONDS_PER_SPOKEN_LINE = 4.0

_DOWNLOAD_FRACTION = 0.15
_MIN_DOWNLOAD_SECONDS = 10.0
_SECONDS_PER_TRANSCRIBE_CHUNK = 25.0
_SECONDS_PER_TRANSLATE_BATCH = 8.0
_RENDER_SECONDS = 6.0


@dataclass(frozen=True)
class JobEstimate:
    seconds: int
    cost_usd: float


def estimate_job(duration_seconds: float, chunk_seconds: int, batch_size: int) -> JobEstimate:
    duration_seconds = max(duration_seconds, 1.0)
    num_chunks = max(1, -(-int(duration_seconds) // chunk_seconds))
    estimated_lines = max(1, int(duration_seconds / _SECONDS_PER_SPOKEN_LINE))
    num_batches = max(1, -(-estimated_lines // batch_size))

    download_seconds = max(_MIN_DOWNLOAD_SECONDS, duration_seconds * _DOWNLOAD_FRACTION)
    transcribe_seconds = num_chunks * _SECONDS_PER_TRANSCRIBE_CHUNK
    translate_seconds = num_batches * _SECONDS_PER_TRANSLATE_BATCH
    total_seconds = round(download_seconds + transcribe_seconds + translate_seconds + _RENDER_SECONDS)

    transcription_cost = (duration_seconds / 60.0) * _WHISPER_COST_PER_MINUTE
    translation_tokens = estimated_lines * _ESTIMATED_TOKENS_PER_LINE
    translation_cost = (translation_tokens / 1_000_000) * _TRANSLATION_COST_PER_MILLION_TOKENS
    total_cost = round(transcription_cost + translation_cost, 2)

    return JobEstimate(seconds=total_seconds, cost_usd=max(0.01, total_cost))


def format_estimate_duration(seconds: int) -> str:
    if seconds < 60:
        return "less than a minute"
    minutes = round(seconds / 60)
    if minutes <= 1:
        return "about 1 minute"
    if minutes < 60:
        return f"about {minutes} minutes"
    hours = minutes / 60
    return f"about {hours:.1f} hours"
