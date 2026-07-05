from typing import Callable

from openai import OpenAI
from pydantic import BaseModel
from tenacity import retry, stop_after_attempt, wait_exponential

from app.schemas import language_name
from app.services.transcription import TranscriptLine


class TranslationError(Exception):
    pass


class TranslationBatch(BaseModel):
    translations: list[str]


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=2, min=2, max=20), reraise=True)
def _translate_batch(
    client: OpenAI,
    batch: list[str],
    target_language_name: str,
    model: str,
    correction: bool = False,
) -> list[str]:
    numbered = "\n".join(f"{i + 1}. {line}" for i, line in enumerate(batch))
    correction_note = (
        "\n\nIMPORTANT: your previous response did not contain exactly "
        f"{len(batch)} translations in the same order as the input. "
        "You must return exactly one translation per numbered input line, in order."
        if correction
        else ""
    )
    prompt = (
        f"Translate each numbered line below into {target_language_name}. "
        "These are lines of dialogue transcribed from a TV show episode. "
        "Preserve meaning, tone, and register; keep translations concise like subtitle lines. "
        f"Return exactly {len(batch)} translations, in the same order, one per input line."
        f"{correction_note}\n\n{numbered}"
    )

    completion = client.chat.completions.parse(
        model=model,
        messages=[
            {"role": "system", "content": "You are a professional subtitle translator."},
            {"role": "user", "content": prompt},
        ],
        response_format=TranslationBatch,
    )
    parsed = completion.choices[0].message.parsed
    if parsed is None:
        return []
    return parsed.translations


def translate_lines(
    client: OpenAI,
    lines: list[TranscriptLine],
    target_language: str,
    model: str,
    batch_size: int,
    on_progress: Callable[[int, int], None] | None = None,
) -> list[str]:
    target_name = language_name(target_language)
    texts = [line.text for line in lines]
    results: list[str] = []
    total_batches = max(1, (len(texts) + batch_size - 1) // batch_size)

    for batch_index, start in enumerate(range(0, len(texts), batch_size)):
        batch = texts[start : start + batch_size]

        translated = _translate_batch(client, batch, target_name, model)
        if len(translated) != len(batch):
            translated = _translate_batch(client, batch, target_name, model, correction=True)

        if len(translated) != len(batch):
            translated = []
            for idx, single in enumerate(batch):
                try:
                    single_result = _translate_batch(client, [single], target_name, model)
                except Exception as exc:
                    raise TranslationError(f"Failed to translate line {start + idx + 1}: {exc}") from exc
                if len(single_result) != 1:
                    raise TranslationError(
                        f"Failed to translate line {start + idx + 1}: model returned malformed output"
                    )
                translated.append(single_result[0])

        results.extend(translated)

        if on_progress is not None:
            on_progress(batch_index + 1, total_batches)

    return results
