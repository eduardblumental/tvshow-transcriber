from dataclasses import dataclass
from typing import Callable

from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential

from app.services.chunking import AudioChunk


class TranscriptionError(Exception):
    pass


@dataclass
class TranscriptLine:
    start: float
    end: float
    text: str


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=2, min=2, max=20), reraise=True)
def _transcribe_chunk(client: OpenAI, chunk: AudioChunk, language: str, model: str):
    with chunk.path.open("rb") as f:
        return client.audio.transcriptions.create(
            model=model,
            file=f,
            language=language,
            response_format="verbose_json",
            timestamp_granularities=["segment"],
        )


def transcribe_chunks(
    client: OpenAI,
    chunks: list[AudioChunk],
    source_language: str,
    model: str,
    on_progress: Callable[[int, int], None] | None = None,
) -> list[TranscriptLine]:
    lines: list[TranscriptLine] = []

    for index, chunk in enumerate(chunks):
        try:
            result = _transcribe_chunk(client, chunk, source_language, model)
        except Exception as exc:
            raise TranscriptionError(
                f"Transcription failed for audio segment starting at {chunk.start_offset:.0f}s: {exc}"
            ) from exc

        for segment in result.segments or []:
            text = segment.text.strip()
            if not text:
                continue
            lines.append(
                TranscriptLine(
                    start=chunk.start_offset + segment.start,
                    end=chunk.start_offset + segment.end,
                    text=text,
                )
            )

        if on_progress is not None:
            on_progress(index + 1, len(chunks))

    return lines
