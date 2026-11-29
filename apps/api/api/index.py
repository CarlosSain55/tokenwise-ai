"""Vercel entry point: every request is routed here (see ../vercel.json).

Exposes the FastAPI ASGI app as `app`. The project root (apps/api) is added to the
import path so `app.main` resolves inside the serverless function.

Sentence embeddings stay on: the model (~65 MB) is downloaded on the first request
of a new instance into the temporary folder, the only writable place on Vercel.
"""

import os
import sys
import tempfile
from pathlib import Path

_TMP = tempfile.gettempdir()
os.environ.setdefault("FASTEMBED_CACHE_PATH", os.path.join(_TMP, "fastembed_cache"))
os.environ.setdefault("HF_HOME", os.path.join(_TMP, "huggingface"))
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app  # noqa: F401
