from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    max_upload_mb: int = 10
    max_agent_iterations: int = 8
    llm_timeout_seconds: int = 30
    demo_mode: bool = False
    database_path: str = str(BASE_DIR / "backend" / "data" / "workflow_agent.db")
    upload_dir: str = str(BASE_DIR / "backend" / "data" / "uploads")
    sample_data_dir: str = str(BASE_DIR / "sample_data")
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def has_valid_api_key(self) -> bool:
        key = (self.gemini_api_key or "").strip()
        return bool(key) and key != "your_gemini_api_key_here"


@lru_cache
def get_settings() -> Settings:
    return Settings()
