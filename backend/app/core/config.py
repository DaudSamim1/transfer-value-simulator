"""Application settings, sourced from environment variables (.env supported)."""
from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Directory holding the prepared parquet artefacts produced by the ETL.
    data_dir: Path = Path("data/prep")

    # CORS origins allowed to call the API (the Vite dev server + docker host).
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://localhost:8080",
        "http://localhost:3000",
    ]

    api_title: str = "Transfer Value Transition Simulator API"
    api_version: str = "1.0.0"


settings = Settings()
