"""TokenWise FastAPI application entry point (`uvicorn app.main:app`)."""

import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.auth import bearer_token, decode_token
from app.core.config import settings
from app.db.migrate import upgrade_to_head
from app.engine import claude_tokens, semantic
from app.engine.claude_tokens import TokenCountUnavailable
from app.middleware.rate_limit import RateLimitMiddleware, build_store
from app.middleware.request_size import RequestSizeLimitMiddleware

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.run_migrations_on_startup:
        upgrade_to_head()
    # Load the embedding model in the background so the first request is fast.
    threading.Thread(target=semantic.warm_up, name="semantic-warm-up", daemon=True).start()
    yield


def _rate_limit_subject(authorization: str) -> str | None:
    token = bearer_token(authorization)
    identity = decode_token(token) if token else None
    return identity.subject if identity else None


def create_app() -> FastAPI:
    claude_tokens.configure(settings.anthropic_api_key)
    semantic.configure(settings.semantic_ranking, settings.semantic_model)

    app = FastAPI(title=settings.app_name, version=settings.version, lifespan=lifespan)

    # Starlette runs the last-added middleware first: CORS -> rate limit -> size limit.
    app.add_middleware(RequestSizeLimitMiddleware, max_bytes=settings.max_request_bytes)
    app.add_middleware(
        RateLimitMiddleware,
        max_requests=settings.rate_limit_requests,
        user_max_requests=settings.rate_limit_user_requests,
        window_seconds=settings.rate_limit_window_seconds,
        store=build_store(settings.rate_limit_backend, settings.redis_url),
        trust_proxy_headers=settings.trust_proxy_headers,
        identify_user=_rate_limit_subject,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_origin_regex=settings.cors_origin_regex or None,
        allow_credentials=False,  # auth uses bearer tokens, not cookies
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type", "Authorization"],
    )

    @app.exception_handler(TokenCountUnavailable)
    async def token_count_unavailable(_: Request, error: TokenCountUnavailable):
        return JSONResponse(
            status_code=503,
            content={"detail": {"code": "TOKEN_COUNT_UNAVAILABLE", "message": str(error)}},
        )

    app.include_router(api_router)
    return app


app = create_app()
