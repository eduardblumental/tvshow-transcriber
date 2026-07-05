from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    openai_api_key: str
    storage_dir: Path = Path("storage")
    db_path: Path = Path("storage/jobs.db")

    chunk_seconds: int = 600
    max_chunk_bytes: int = 24 * 1024 * 1024
    translation_batch_size: int = 25
    transcription_model: str = "whisper-1"
    translation_model: str = "gpt-4.1"

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.db_path}"

    @property
    def jobs_dir(self) -> Path:
        return self.storage_dir / "jobs"


settings = Settings()
