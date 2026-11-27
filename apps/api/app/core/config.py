"""Environment-driven settings, with local-first defaults.

Every field can be overridden by an upper-case environment variable or `.env` entry,
e.g. ``RATE_LIMIT_REQUESTS=60``.
"""

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "TokenWise AI API"
    version: str = "0.2.0"

    # --- Database ---
    database_url: str = "sqlite:///./tokenwise.db"
    # Anonymous token-count metrics for /stats (never prompt text).
    record_metrics: bool = True
    # Apply Alembic migrations when the app starts (safe to run repeatedly).
    run_migrations_on_startup: bool = True

    # --- Sign-in (tokens are issued by the web app after Google/GitHub login) ---
    # Shared HS256 secret; must equal API_TOKEN_SECRET in apps/web/.env.local.
    # Unset = sign-in disabled, everyone is a guest.
    api_token_secret: str | None = None
    api_token_issuer: str = "tokenwise-web"
    api_token_audience: str = "tokenwise-api"
    # Claude counting spends the server owner's Anthropic quota: signed-in users only.
    claude_requires_login: bool = True

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    # Also allow the website on this machine or the local network (any port):
    # localhost, 127.0.0.1 and private addresses (192.168.x.x, 10.x.x.x, 172.16-31.x.x).
    # The API uses no cookies, so this only lets local pages call it. Set to "" when
    # hosting publicly and list exact origins in CORS_ORIGINS instead.
    cors_origin_regex: str = (
        r"^http://(localhost|127\.0\.0\.1|192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
        r"|172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})(:\d{1,5})?$"
    )

    # --- Abuse protection for CPU-heavy analysis endpoints ---
    rate_limit_requests: int = Field(default=30, ge=1)  # guests, per IP
    rate_limit_user_requests: int = Field(default=120, ge=1)  # signed-in users, per account
    rate_limit_window_seconds: int = Field(default=60, ge=1)
    # "redis" shares limits across processes/serverless instances (needs REDIS_URL).
    rate_limit_backend: Literal["memory", "redis"] = "memory"
    redis_url: str | None = None
    # Enable only behind a trusted proxy (Vercel, Render, nginx) that sets X-Forwarded-For.
    trust_proxy_headers: bool = False
    max_request_bytes: int = Field(default=256 * 1024, ge=1)

    # --- Claude token counting (exact, via Anthropic's count_tokens API) ---
    # Without a key, Claude models are listed as unavailable. Text is sent to Anthropic.
    anthropic_api_key: str | None = None

    # --- Meaning-based ranking (optional: pip install ".[semantic]") ---
    semantic_ranking: bool = True
    semantic_model: str = "BAAI/bge-small-en-v1.5"
    # Cosine similarity at/above which a block counts as relevant to the query.
    semantic_relevance_threshold: float = Field(default=0.62, ge=0, le=1)

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
