"""Vercel entry point: every request is routed here (see ../vercel.json).

Exposes the FastAPI ASGI app as `app`. The project root (apps/api) is added to the
import path so `app.main` resolves inside the serverless function.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app  # noqa: F401
