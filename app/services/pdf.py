from pathlib import Path

import weasyprint
from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.schemas import is_rtl_language, language_name
from app.services.transcription import TranscriptLine

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
_env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)), autoescape=select_autoescape(["html"]))

_FONT_MAP = {
    "ja": "Noto Sans CJK JP",
    "ko": "Noto Sans CJK KR",
    "zh": "Noto Sans CJK SC",
    "ar": "Noto Sans Arabic",
    "he": "Noto Sans Hebrew",
    "hi": "Noto Sans Devanagari",
    "th": "Noto Sans Thai",
}
_DEFAULT_FONT = "Noto Sans"

_FONT_SIZE_PRESETS = {
    "small": {"body": "11pt", "title": "18pt", "meta": "10pt", "timestamp": "8.5pt", "running": "9pt"},
    "medium": {"body": "13pt", "title": "20pt", "meta": "11pt", "timestamp": "9.5pt", "running": "10pt"},
    "large": {"body": "16pt", "title": "24pt", "meta": "13pt", "timestamp": "11pt", "running": "11pt"},
}


def font_family_for_language(code: str) -> str:
    return _FONT_MAP.get(code, _DEFAULT_FONT)


def format_timestamp(seconds: float) -> str:
    total = int(seconds)
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def render_pdf(
    video_title: str,
    source_language: str,
    target_language: str,
    font_size: str,
    lines: list[TranscriptLine],
    translations: list[str],
    output_path: Path,
) -> None:
    pairs = [
        {
            "timestamp": format_timestamp(line.start),
            "source_text": line.text,
            "translated_text": translation,
        }
        for line, translation in zip(lines, translations)
    ]

    sizes = _FONT_SIZE_PRESETS.get(font_size, _FONT_SIZE_PRESETS["small"])
    source_dir = "rtl" if is_rtl_language(source_language) else "ltr"
    target_dir = "rtl" if is_rtl_language(target_language) else "ltr"

    template = _env.get_template("pdf/script.html")
    html_str = template.render(
        title=video_title,
        source_language_name=language_name(source_language),
        target_language_name=language_name(target_language),
        source_font=font_family_for_language(source_language),
        target_font=font_family_for_language(target_language),
        pairs=pairs,
        sizes=sizes,
        source_dir=source_dir,
        target_dir=target_dir,
        source_align="right" if source_dir == "rtl" else "left",
        target_align="right" if target_dir == "rtl" else "left",
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    weasyprint.HTML(string=html_str).write_pdf(target=str(output_path))
