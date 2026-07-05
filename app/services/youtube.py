import shutil
from pathlib import Path
from urllib.parse import urlparse

import yt_dlp

_ALLOWED_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}


def is_youtube_url(url: str) -> bool:
    try:
        host = urlparse(url).hostname or ""
    except ValueError:
        return False
    host = host.lower()
    return host in _ALLOWED_HOSTS


def download_audio(youtube_url: str, dest_dir: Path) -> tuple[Path, str]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    ydl_opts = {
        "format": "bestaudio/best",
        "noplaylist": True,
        "outtmpl": str(dest_dir / "source.%(ext)s"),
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "64",
            }
        ],
        "ffmpeg_location": shutil.which("ffmpeg"),
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(youtube_url, download=True)

    title = (info or {}).get("title") or "Untitled"

    audio_path = dest_dir / "source.mp3"
    if not audio_path.exists():
        raise RuntimeError("yt-dlp did not produce the expected audio file")

    return audio_path, title


def get_duration_seconds(youtube_url: str) -> tuple[float, str]:
    ydl_opts = {
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(youtube_url, download=False)

    duration = float((info or {}).get("duration") or 0)
    title = (info or {}).get("title") or "Untitled"
    return duration, title
