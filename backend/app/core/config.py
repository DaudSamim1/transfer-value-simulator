"""Application settings, sourced from environment variables (.env supported)."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Self

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_CORS = [
    "http://localhost:5173",
    "http://localhost:8080",
    "http://localhost:3000",
]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Directory holding the prepared parquet artefacts produced by the ETL.
    data_dir: Path = Path("data/prep")

    # CORS origins allowed to call the API (the Vite dev server + docker host).
    cors_origins: list[str] = list(_DEFAULT_CORS)

    api_title: str = "Transfer Value Transition Simulator API"
    api_version: str = "1.0.0"

    @model_validator(mode="after")
    def _append_deployment_cors(self) -> Self:
        extras: list[str] = []
        vercel_url = os.environ.get("VERCEL_URL")
        if vercel_url:
            extras.append(f"https://{vercel_url}")
        production = os.environ.get("VERCEL_PROJECT_PRODUCTION_URL")
        if production:
            extras.append(f"https://{production}")
        env_list = os.environ.get("CORS_ORIGINS", "")
        if env_list.strip():
            extras.extend(part.strip() for part in env_list.split(",") if part.strip())
        if extras:
            self.cors_origins = list(dict.fromkeys([*self.cors_origins, *extras]))
        return self


settings = Settings()
