"""FastAPI application entrypoint."""
from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import players, transitions
from app.core.config import settings
from app.data.loader import get_data_store


def _cors_origins() -> list[str]:
    """Allowed browser origins, including Vercel preview/production URLs."""
    origins = list(settings.cors_origins)
    extra = os.getenv("CORS_ORIGINS", "")
    if extra.strip():
        origins.extend(o.strip() for o in extra.split(",") if o.strip())
    vercel_url = os.getenv("VERCEL_URL")
    if vercel_url:
        origins.append(f"https://{vercel_url}")
    prod = os.getenv("VERCEL_PROJECT_PRODUCTION_URL")
    if prod:
        origins.append(f"https://{prod}")
    railway = os.getenv("RAILWAY_PUBLIC_DOMAIN")
    if railway:
        origins.append(f"https://{railway}")
    # De-dupe while preserving order.
    seen: set[str] = set()
    unique: list[str] = []
    for o in origins:
        if o not in seen:
            seen.add(o)
            unique.append(o)
    return unique


def create_app() -> FastAPI:
    app = FastAPI(title=settings.api_title, version=settings.api_version)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors_origins(),
        allow_origin_regex=r"https://(.*\.vercel\.app|.*\.onrender\.com|.*\.up\.railway\.app)",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(players.router)
    app.include_router(transitions.router)

    @app.get("/api/health", tags=["meta"])
    def health() -> dict:
        store = get_data_store()
        return {"status": "ok", "data": store.meta.get("counts", {})}

    @app.on_event("startup")
    def _warm_cache() -> None:
        # Load the parquet artefacts once at boot so the first request is fast
        # and a missing-data misconfiguration fails loudly on startup.
        get_data_store()

    return app


app = create_app()
