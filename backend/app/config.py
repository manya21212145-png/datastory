"""Application settings, read from environment variables or backend/.env."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "DataStory API"
    environment: str = "development"

    # Comma-separated list of allowed frontend origins
    cors_origins: str = "http://localhost:3000"

    # Supabase project settings (Project Settings -> API / JWT Keys)
    supabase_url: str = ""
    # Public "publishable" key (sb_publishable_...). Safe to share; RLS protects the data.
    supabase_publishable_key: str = ""
    # Only needed for older projects that still sign tokens with the legacy HS256 secret.
    # New projects use asymmetric signing keys, verified through the JWKS endpoint.
    supabase_jwt_secret: str = ""
    supabase_jwt_audience: str = "authenticated"

    # Google Gemini (optional). Without a key, insights and questions use built-in rules.
    gemini_api_key: str = ""
    gemini_model: str = "gemini-flash-lite-latest"
    ai_daily_question_limit: int = 50

    # Processing limits (SRS v1.1 section 8.6)
    max_upload_mb: int = 20
    max_rows: int = 100_000
    max_columns: int = 200
    processing_timeout_seconds: int = 60

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
