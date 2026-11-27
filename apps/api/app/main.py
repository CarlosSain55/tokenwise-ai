"""TokenWise FastAPI application entry point (`uvicorn app.main:app`)."""

import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.auth import bearer_token, decode_token
from app.core.config import Settings, settings
from app.db.migrate import upgrade_to_head
from app.engine import claude_tokens, semantic
from app.engine.claude_tokens import TokenCountUnavailable
from app.middleware.hardening import ErrorShieldMiddleware, SecurityHeadersMiddleware
from app.middleware.rate_limit import RateLimitMiddleware, build_store
from app.middleware.request_size import RequestSizeLimitMiddleware

logger = logging.getLogger("tokenwise")


class UnsafeConfiguration(RuntimeError):
    """Raised at start-up when production settings are unsafe."""


def check_production_settings(config: Settings) -> None:
    """Refuse to start in production with unsafe settings; log softer warnings."""
    if not config.is_production:
        return
    errors, warnings = config.production_problems()
    for warning in warnings:
        logger.warning("Production setting: %s", warning)
    if errors:
        raise UnsafeConfiguration(
            "Refusing to start with ENVIRONMENT=production:\n- " + "\n- ".join(errors)
        )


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


def create_app(config: Settings = settings) -> FastAPI:
    check_production_settings(config)
    claude_tokens.configure(config.anthropic_api_key)
    semantic.configure(config.semantic_ranking, config.semantic_model)

    # The interactive API docs describe every endpoint: local development only.
    docs = not config.is_production
    app = FastAPI(
        title=config.app_name,
        version=config.version,
        lifespan=lifespan,
        docs_url="/docs" if docs else None,
        redoc_url="/redoc" if docs else None,
        openapi_url="/openapi.json" if docs else None,
    )

    # Starlette runs the last-added middleware first, so the request passes:
    # CORS -> security headers -> error shield -> rate limit -> size limit -> routes.
    app.add_middleware(RequestSizeLimitMiddleware, max_bytes=config.max_request_bytes)
    app.add_middleware(
        RateLimitMiddleware,
        max_requests=config.rate_limit_requests,
        user_max_requests=config.rate_limit_user_requests,
        window_seconds=config.rate_limit_window_seconds,
        store=build_store(config.rate_limit_backend, config.redis_url),
        trust_proxy_headers=config.trust_proxy_headers,
        identify_user=_rate_limit_subject,
    )
    app.add_middleware(ErrorShieldMiddleware)
    app.add_middleware(SecurityHeadersMiddleware, hsts=config.is_production)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.allowed_origins,
        allow_origin_regex=config.effective_cors_origin_regex,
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
