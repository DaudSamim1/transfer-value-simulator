"""Vercel serverless entrypoint — exposes the FastAPI ASGI app at /api/*."""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Configure paths before any `app` imports (Settings reads DATA_DIR at import time).
REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))
os.environ.setdefault("DATA_DIR", str(BACKEND_DIR / "data" / "prep"))
os.environ.setdefault("VERCEL", "1")

from app.main import app  # noqa: E402  (import after env setup)

__all__ = ["app"]
