from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    database_url: str
    target_club: str = ""
    env: str = "development"
    secret_key: str | None = None
    cors_origins: str = ""
    env_name: str = "local"

    loki_enabled: bool = False
    loki_url: str | None = None

    smtp_host: str | None = None
    smtp_port: int = 1025
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str = "noreply@plavdata.local"
    smtp_tls: bool = False

    admin_notify_email: str = ""
    yarmill_api_base: str | None = None

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def require_secret_key_outside_development(self) -> "Settings":
        if self.env != "development" and not self.secret_key:
            raise ValueError("SECRET_KEY environment variable must be set in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
