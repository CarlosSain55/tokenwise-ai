"""TokenWise FastAPI application entry point (`uvicorn app.main:app`)."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.config import settings
from app.db import models  # noqa: F401 - registers mapped tables before create_all
from app.db.base import Base
from app.db.session import engine
from app.engine import claude_tokens, semantic
from app.engine.claude_tokens import TokenCountUnavailable
from app.middleware.rate_limit import RateLimitMiddleware, build_store
from app.middleware.request_size import RequestSizeLimitMiddleware


@asynccontextmanager
async def lifespan(_: FastAPI):
    # MVP creates local tables automatically; migrate with Alembic before production.
    Base.metadata.create_all(bind=engine)
    yield


def create_app() -> FastAPI:
    claude_tokens.configure(settings.anthropic_api_key)
    semantic.configure(settings.semantic_ranking, settings.semantic_model)

    app = FastAPI(title=settings.app_name, version=settings.version, lifespan=lifespan)

    # Starlette runs the last-added middleware first: CORS -> rate limit -> size limit.
    app.add_middleware(RequestSizeLimitMiddleware, max_bytes=settings.max_request_bytes)
    app.add_middleware(
        RateLimitMiddleware,
        max_requests=settings.rate_limit_requests,
        window_seconds=settings.rate_limit_window_seconds,
        store=build_store(settings.rate_limit_backend, settings.redis_url),
        trust_proxy_headers=settings.trust_proxy_headers,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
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
