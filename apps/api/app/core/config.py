"""Environment-driven settings, with local-first defaults.

Every field can be overridden by an upper-case environment variable or `.env` entry,
e.g. ``RATE_LIMIT_REQUESTS=60``.
"""

from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Website on this machine or the local network (any port): localhost, 127.0.0.1 and
# private addresses (192.168.x.x, 10.x.x.x, 172.16-31.x.x). Development default only.
LOCAL_NETWORK_ORIGIN_REGEX = (
    r"^http://(localhost|127\.0\.0\.1|192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}"
    r"|172\.(1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})(:\d{1,5})?$"
)
MIN_SECRET_LENGTH = 32


class Settings(BaseSettings):
    app_name: str = "TokenWise AI API"
    version: str = "0.3.0"
    # "production" enables start-up safety checks and stricter defaults (see below).
    environment: Literal["development", "production"] = "development"

    # --- Database ---
    # SQLite (default), MySQL or PostgreSQL. "postgres://" URLs from hosts such as
    # Render/Neon/Supabase are accepted as-is and use the psycopg driver.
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
    # Comma-separated emails of admins: only they can see the Overview/History pages
    # and the server-wide /stats. Must match ADMIN_EMAILS in the website's settings.
    admin_emails: str = ""

    # Exact website origins allowed to call the API (comma-separated).
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    # Extra origins as a regular expression. Unset = automatic: in development the
    # website may also be opened via 127.0.0.1 or a local-network address; in
    # production nothing extra is allowed. "" turns it off explicitly.
    cors_origin_regex: str | None = None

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

    # --- Meaning-based similarity (optional: pip install ".[semantic]") ---
    semantic_ranking: bool = True
    semantic_model: str = "BAAI/bge-small-en-v1.5"
    # Cosine similarity at/above which a sentence counts as related to the instruction.
    semantic_relevance_threshold: float = Field(default=0.62, ge=0, le=1)

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("database_url")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Hosts hand out 'postgres://...'; SQLAlchemy needs a dialect+driver."""
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix) :]
        return value

    @property
    def admin_email_set(self) -> frozenset[str]:
        return frozenset(
            email.strip().casefold() for email in self.admin_emails.split(",") if email.strip()
        )

    def is_admin_email(self, email: str | None) -> bool:
        return bool(email) and email.casefold() in self.admin_email_set

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def effective_cors_origin_regex(self) -> str | None:
        if self.cors_origin_regex is None:
            return None if self.is_production else LOCAL_NETWORK_ORIGIN_REGEX
        return self.cors_origin_regex or None

    def production_problems(self) -> tuple[list[str], list[str]]:
        """(errors that block start-up, warnings) for ENVIRONMENT=production."""
        errors: list[str] = []
        warnings: list[str] = []
        origins = self.allowed_origins
        if not origins:
            errors.append("CORS_ORIGINS is empty: set it to your website's URL.")
        for origin in origins:
            if not origin.startswith("https://"):
                errors.append(
                    f"CORS_ORIGINS contains '{origin}': production origins must be https:// "
                    "(your public website URL)."
                )
        if self.api_token_secret is not None and len(self.api_token_secret) < MIN_SECRET_LENGTH:
            errors.append(
                f"API_TOKEN_SECRET is shorter than {MIN_SECRET_LENGTH} characters; use a long "
                "random value (the same in the website's settings)."
            )
        if self.rate_limit_backend == "redis" and not self.redis_url:
            errors.append("RATE_LIMIT_BACKEND=redis needs REDIS_URL.")
        if self.database_url.startswith("sqlite"):
            warnings.append(
                "DATABASE_URL uses SQLite: on most hosts the file is wiped on redeploy. "
                "Use a hosted PostgreSQL database (e.g. Neon's free tier)."
            )
        if not self.trust_proxy_headers:
            warnings.append(
                "TRUST_PROXY_HEADERS is false: behind a host's proxy every visitor shares "
                "one rate limit. Set it to true on Render/Railway/Fly."
            )
        if not self.api_token_secret:
            warnings.append("API_TOKEN_SECRET is not set: sign-in is disabled (guests only).")
        if not self.admin_email_set:
            warnings.append("ADMIN_EMAILS is empty: nobody can open the admin pages.")
        return errors, warnings


settings = Settings()
