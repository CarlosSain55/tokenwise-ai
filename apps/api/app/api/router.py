"""Combine all public API routers under /api/v1."""

from fastapi import APIRouter

from app.api.routes.health import router as health_router
from app.api.routes.me import router as me_router
from app.api.routes.models import router as models_router
from app.api.routes.stats import router as stats_router
from app.api.routes.tokens import router as tokens_router
from app.features.context.router import router as context_router
from app.features.optimization.router import router as optimization_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health_router)
api_router.include_router(models_router)
api_router.include_router(stats_router)
api_router.include_router(tokens_router)
api_router.include_router(me_router)
api_router.include_router(optimization_router)
api_router.include_router(context_router)
