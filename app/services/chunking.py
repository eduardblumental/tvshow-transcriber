import csv
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass
class AudioChunk:
    path: Path
    start_offset: float


def _run_ffmpeg_segment(source: Path, out_dir: Path, stem: str, segment_seconds: float) -> list[tuple[Path, float]]:
    out_dir.mkdir(parents=True, exist_ok=True)
    segment_list = out_dir / f"{stem}_segments.csv"
    pattern = out_dir / f"{stem}_%03d.mp3"

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(source),
            "-f",
            "segment",
            "-segment_time",
            str(segment_seconds),
            "-reset_timestamps",
            "1",
            "-c",
            "copy",
            "-segment_list",
            str(segment_list),
            "-segment_list_type",
            "csv",
            str(pattern),
        ],
        check=True,
        capture_output=True,
    )

    results = []
    with segment_list.open(newline="") as f:
        for row in csv.reader(f):
            if not row:
                continue
            filename, start = row[0], float(row[1])
            results.append((out_dir / Path(filename).name, start))
    return results


def _split_if_oversized(path: Path, base_offset: float, segment_seconds: float, max_bytes: int) -> list[AudioChunk]:
    if path.stat().st_size <= max_bytes or segment_seconds < 30:
        return [AudioChunk(path=path, start_offset=base_offset)]

    half_seconds = segment_seconds / 2
    sub_dir = path.parent / f"{path.stem}_split"
    sub_segments = _run_ffmpeg_segment(path, sub_dir, path.stem, half_seconds)

    chunks: list[AudioChunk] = []
    for sub_path, sub_start in sub_segments:
        chunks.extend(_split_if_oversized(sub_path, base_offset + sub_start, half_seconds, max_bytes))
    return chunks


def split_audio(audio_path: Path, chunk_dir: Path, chunk_seconds: int, max_chunk_bytes: int) -> list[AudioChunk]:
    segments = _run_ffmpeg_segment(audio_path, chunk_dir, "chunk", chunk_seconds)

    chunks: list[AudioChunk] = []
    for path, start in segments:
        chunks.extend(_split_if_oversized(path, start, chunk_seconds, max_chunk_bytes))
    return chunks
