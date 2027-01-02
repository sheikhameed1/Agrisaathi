"""Application settings with strict development vs production validation."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    """Typed environment configuration loaded once at startup."""

    model_config = SettingsConfigDict(
        env_file=BACKEND_ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_env: Literal["development", "test", "production"] = "development"
    app_name: str = "Agrisaathi API"
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"

    # Database (PostgreSQL + pgvector via psycopg v3)
    database_url: str = "postgresql://agrisaathi:agrisaathi_dev@localhost:5432/agrisaathi"
    test_database_url: str = "postgresql://agrisaathi:agrisaathi_dev@localhost:5432/agrisaathi_test"
    db_pool_min_size: int = Field(default=2, ge=1)
    db_pool_max_size: int = Field(default=10, ge=2)

    # Session & Cookie Security (HttpOnly SameSite=Strict + CSRF)
    session_secret: str = "change-me-dev-only-session-secret-minimum-32-chars"
    session_ttl_days: int = Field(default=30, ge=1, le=90)
    session_cookie_name: str = "agrisaathi_session"
    csrf_cookie_name: str = "agrisaathi_csrf"
    cookie_secure: bool = False
    cookie_samesite: Literal["strict", "lax"] = "strict"
    pin_max_failed_attempts: int = Field(default=5, ge=3, le=10)
    pin_lockout_minutes: int = Field(default=15, ge=1, le=120)

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Rate limits
    rate_limit_auth_per_minute: int = Field(default=10, ge=1)
    rate_limit_chat_per_minute: int = Field(default=20, ge=1)
    trusted_proxy_cidrs: str = "127.0.0.1/32,::1/128,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"

    # AI Layer (Gemini default; swappable via provider interface)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_fallback_models: str = "gemini-3.1-flash-lite,gemini-3.8-flash,gemini-3-flash-preview,gemini-flash-latest"
    gemini_embed_model: str = "gemini-embedding-2"
    gemini_embed_dim: int = Field(default=768, ge=128, le=3072)
    gemini_timeout_seconds: float = Field(default=30.0, gt=0)
    ai_max_tool_rounds: int = Field(default=5, ge=1, le=10)
    ai_rag_top_k: int = Field(default=4, ge=1, le=10)
    ai_rag_min_similarity: float = Field(default=0.45, ge=0.0, le=1.0)

    # Market & Weather external APIs
    data_gov_api_key: str = ""
    data_gov_resource_id: str = "9ef84268-d588-465a-a308-a864a43d0070"
    data_gov_timeout_seconds: float = Field(default=15.0, gt=0)
    open_meteo_base_url: str = "https://api.open-meteo.com/v1/forecast"
    open_meteo_timeout_seconds: float = Field(default=12.0, gt=0)
    geoapify_api_key: str = ""

    # Default geography (Kanpur Dehat, UP — approximate center)
    default_district: str = "Kanpur Dehat"
    default_state: str = "Uttar Pradesh"
    default_lat: float = Field(default=26.38, ge=-90.0, le=90.0)
    default_lon: float = Field(default=79.95, ge=-180.0, le=180.0)

    # Freshness & configurable prototype thresholds (not official advisories)
    price_stale_days: int = Field(default=3, ge=1)
    weather_stale_hours: int = Field(default=6, ge=1)
    bulletin_stale_days: int = Field(default=7, ge=1)
    store_advantage_pct: float = Field(default=5.0, ge=0.0)
    price_alert_move_pct: float = Field(default=5.0, ge=0.1)
    irrigation_rain_mm_threshold: float = Field(default=5.0, ge=0.0)
    irrigation_rain_prob_threshold: int = Field(default=60, ge=0, le=100)
    spray_wind_kmh_threshold: float = Field(default=15.0, ge=0.0)
    spray_rain_prob_threshold: int = Field(default=40, ge=0, le=100)

    # Action confirmation & undo TTLs
    pending_action_ttl_seconds: int = Field(default=300, ge=60, le=900)
    undo_ttl_seconds: int = Field(default=600, ge=60, le=3600)

    @field_validator("log_level")
    @classmethod
    def _upper_log_level(cls, value: str) -> str:
        return value.upper()

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def gemini_model_chain(self) -> list[str]:
        """Return primary model followed by unique fallback models, capped at 5 models max."""
        raw = [self.gemini_model.strip(), *[m.strip() for m in self.gemini_fallback_models.split(",")]]
        seen: list[str] = []
        for model in raw:
            if model and model not in seen:
                seen.append(model)
            if len(seen) >= 5:
                break
        return seen

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @model_validator(mode="after")
    def _enforce_production_safety(self) -> "Settings":
        if self.db_pool_max_size < self.db_pool_min_size:
            raise ValueError("DB_POOL_MAX_SIZE must be >= DB_POOL_MIN_SIZE")
        if self.is_production:
            if (
                self.session_secret.startswith("change-me")
                or len(self.session_secret) < 32
            ):
                raise ValueError(
                    "Production requires SESSION_SECRET with at least 32 random characters"
                )
            if not self.cookie_secure:
                raise ValueError("Production requires COOKIE_SECURE=true (HTTPS)")
            if "*" in self.cors_origin_list:
                raise ValueError("Production CORS_ORIGINS must not contain wildcard '*'")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Cached settings instance; call get_settings.cache_clear() in tests."""
    return Settings()
