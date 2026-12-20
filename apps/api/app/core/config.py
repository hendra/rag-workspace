from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "RAG Workspace"
    app_env: Literal["development", "test", "production"] = "development"
    api_url: str = "http://localhost:8000"
    app_url: str = "http://localhost:5173"
    log_level: str = "INFO"

    secret_key: str = Field(
        default="dev-insecure-secret-change-me",  # noqa: S105 - dev-only default; production rejects
        min_length=16,
    )
    credentials_encryption_key: str = ""
    credentials_encryption_key_previous: str = ""

    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "rag_workspace"
    postgres_user: str = "rag"
    postgres_password: str = "rag"  # noqa: S105 - local dev default only
    database_url: str = ""

    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    storage_backend: Literal["local", "s3"] = "local"
    storage_local_path: str = "./storage"

    session_cookie_name: str = "rag_session"
    session_ttl_hours: int = 72
    allow_registration: bool = False
    first_run_setup_enabled: bool = True

    default_generation_provider: str = "mock"
    default_embedding_provider: str = "mock"
    default_generation_model: str = "mock-chat"
    default_embedding_model: str = "mock-embed"
    embedding_dimension: int = 384

    openai_compatible_base_url: str = ""
    openai_compatible_api_key: str = ""
    gemini_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"
    ai_gateway_base_url: str = ""
    ai_gateway_api_key: str = ""

    max_upload_mb: int = 25
    max_request_body_mb: int = 30

    otel_enabled: bool = False
    otel_exporter_otlp_endpoint: str = ""
    prometheus_enabled: bool = True

    demo_mode: bool = True
    seed_demo_data: bool = True

    ingest_inline: bool = True

    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    @model_validator(mode="after")
    def _validate_production_security(self) -> "Settings":
        if self.app_env == "production":
            if self.secret_key == "dev-insecure-secret-change-me":  # noqa: S105
                raise ValueError("SECRET_KEY must be set to a secure value in production")
            if len(self.secret_key) < 32:
                raise ValueError("SECRET_KEY must be at least 32 characters in production")
            if not self.credentials_encryption_key:
                raise ValueError("CREDENTIALS_ENCRYPTION_KEY must be set in production")
            if len(self.credentials_encryption_key) < 32:
                raise ValueError(
                    "CREDENTIALS_ENCRYPTION_KEY must be at least 32 characters in production"
                )
        return self

    def sqlalchemy_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    def sqlalchemy_sync_database_url(self) -> str:
        # Same driver for sync contexts (alembic uses async engine in this project).
        return self.sqlalchemy_database_url()


@lru_cache
def get_settings() -> Settings:
    return Settings()
