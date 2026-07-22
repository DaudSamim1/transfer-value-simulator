"""FastAPI application entrypoint."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import hot_players, players, squad_board, transitions
from app.core.config import settings
from app.data.loader import get_data_store


def create_app() -> FastAPI:
    app = FastAPI(title=settings.api_title, version=settings.api_version)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(players.router)
    app.include_router(transitions.router)
    app.include_router(hot_players.router)
    app.include_router(squad_board.router)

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
