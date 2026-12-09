from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, computed_field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_JWT_SECRET = "change-me-in-production-min-32-chars-secret"


class Settings(BaseSettings):
    """Centralized application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "KMKC Notas API"
    app_version: str = "1.0.0"
    environment: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = False
    api_prefix: str = "/api/v1"
    log_level: str = "INFO"

    # Database
    database_url: str = Field(
        default="postgresql+asyncpg://kmkc:kmkc_dev_password@postgres:5432/kmkc_notas"
    )
    database_echo: bool = False
    database_pool_size: int = 10
    database_max_overflow: int = 20

    # Security / JWT
    jwt_secret_key: str = Field(default=_DEFAULT_JWT_SECRET)
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "kmkc-notas-api"
    jwt_audience: str = "kmkc-notas-portal"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    refresh_token_remember_days: int = 30
    rate_limit_enabled: bool = True
    trust_proxy_headers: bool = False

    # CORS & Frontend URL
    cors_origins: list[str] = Field(
        default=["http://localhost:5173", "http://localhost:3000", "http://localhost:8080"]
    )
    frontend_base_url: str = "http://localhost:5173"

    # Storage
    storage_base_dir: Path = Path("/app/storage")
    max_upload_size_bytes: int = 60 * 1024 * 1024  # 60 MB
    max_batch_upload_files: int = 10

    # Initial Matriz / Admin seed configuration
    matriz_legal_name: str = "KMKC Transportes & Turismo Ltda"
    matriz_trade_name: str = "Matriz — KMKC Transportes"
    matriz_cnpj: str = "09876543000121"
    seed_admin_name: str = "Lucas Oliveira"
    seed_admin_username: str = "lucasoliveira"
    seed_admin_password: str = "Kmkc@2026!"
    seed_super_admin_name: str = "Master"
    seed_super_admin_username: str = "master"
    seed_super_admin_password: str = "Master@2026!"

    # Server & Docker monitoring (read-only socket proxy URL)
    docker_proxy_url: str | None = None

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        """Reject insecure default JWT secrets when running in production or staging."""
        if self.environment in ("production", "staging"):
            if self.jwt_secret_key == _DEFAULT_JWT_SECRET or len(self.jwt_secret_key) < 32:
                raise ValueError(
                    "JWT_SECRET_KEY deve ser configurada com pelo menos 32 caracteres em produção/homologação."
                )
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def sync_database_url(self) -> str:
        """Return a synchronous connection string if needed for tooling."""
        return self.database_url.replace("+asyncpg", "+psycopg2").replace("+aiosqlite", "")


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
