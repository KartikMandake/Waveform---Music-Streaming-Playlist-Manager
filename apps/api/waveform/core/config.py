from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="WAVEFORM_", extra="ignore")

    environment: str = "local"
    database_url: SecretStr = SecretStr("postgresql+asyncpg://waveform:waveform-local-postgres@localhost:5432/waveform")
    redis_url: SecretStr = SecretStr("redis://localhost:6379/0")
    s3_endpoint_url: str | None = "http://localhost:9000"
    s3_region: str = "us-east-1"
    s3_bucket: str = "waveform-media"
    s3_access_key: SecretStr = SecretStr("waveform-local")
    s3_secret_key: SecretStr = SecretStr("waveform-local-object-storage")
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:4173", "http://localhost:5173"])
    model_directory: str = "/opt/waveform-model"
    media_signing_key: SecretStr = SecretStr("waveform-local-media-signing-key-change-in-production")
    media_token_seconds: int = Field(default=900, ge=1, le=3600)
    auto_seed: bool = False
    jwt_signing_key: SecretStr = SecretStr("waveform-local-login-signing-key-change-in-production")
    jwt_hours: int = Field(default=24, ge=1, le=168)
    ai_requests_per_minute: int = Field(default=30, ge=1, le=1000)
    recent_exclusion_count: int = Field(default=3, ge=0, le=100)
    recommendation_cache_seconds: int = Field(default=60, ge=1, le=300)
    semantic_weight: float = Field(default=.45,ge=0,le=1)
    mood_weight: float = Field(default=.25,ge=0,le=1)
    affinity_weight: float = Field(default=.20,ge=0,le=1)
    novelty_weight: float = Field(default=.10,ge=0,le=1)
    history_half_life_days: float = Field(default=14,gt=0,le=365)
    gemini_api_key: SecretStr = Field(default=SecretStr(""),validation_alias=AliasChoices("WAVEFORM_GEMINI_API_KEY","GEMINI_API_KEY"))
    gemini_model: str = "gemini-2.5-flash"
    llm_timeout_seconds: float = Field(default=1.5, gt=0, le=10)
    worker_required: bool = True
    redis_required: bool = True
    public_origin: str = "http://localhost:4173"
    api_public_url: str = ""
    frontend_origin: str = "http://localhost:4173"
    api_root_path: str = "/api"
    media_delivery: Literal["proxy", "presigned"] = "proxy"
    release_sha: str = Field(default='development', validation_alias=AliasChoices('WAVEFORM_RELEASE_SHA', 'RENDER_GIT_COMMIT'))
    inference_concurrency: int = Field(default=1, ge=1, le=4)
    web_directory: str = ""
    retention_interval_seconds: int = Field(default=3600, ge=60)
    oidc_issuer: str = ""
    oidc_client_id: str = ""
    oidc_client_secret: SecretStr = SecretStr("")
    otel_endpoint: str = ""

    @model_validator(mode="after")
    def valid_weights(self):
        if abs(self.semantic_weight+self.mood_weight+self.affinity_weight+self.novelty_weight-1)>1e-6:
            raise ValueError("Recommendation weights must sum to one")
        if self.environment != "local":
            if any(len(key.get_secret_value()) < 32 or "waveform-local" in key.get_secret_value() for key in (self.jwt_signing_key,self.media_signing_key)):
                raise ValueError("Public deployments need independent random signing keys of at least 32 characters")
            if self.jwt_signing_key == self.media_signing_key:
                raise ValueError("Login and media signing keys must be independent")
            if not self.public_origin.startswith("https://") or not self.oidc_issuer.startswith("https://") or not self.oidc_client_id:
                raise ValueError("Public deployments require an HTTPS origin and configured OIDC identity provider")
            for origin in (self.frontend_origin, self.api_public_url):
                parsed = urlsplit(origin)
                if parsed.scheme != "https" or not parsed.netloc or parsed.path or parsed.query or parsed.fragment or parsed.username:
                    raise ValueError("Public frontend/API origins must be exact HTTPS origins without paths")
            if self.cors_origins != [self.frontend_origin]:
                raise ValueError("Public CORS must allow only the configured frontend origin")
            if self.s3_endpoint_url and not self.s3_endpoint_url.startswith("https://"):
                raise ValueError("Public object storage requires HTTPS")
            if not self.s3_bucket or not self.s3_region:
                raise ValueError("Public object storage requires a bucket and region")
            if self.auto_seed:
                raise ValueError("Run catalog ingestion explicitly before public deployment")
        return self


@lru_cache
def get_settings() -> Settings:
    # Deliberately does not load legacy backend/.env or any Atlas configuration.
    return Settings()
