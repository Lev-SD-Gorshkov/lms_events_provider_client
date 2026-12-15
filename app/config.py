from functools import lru_cache
from typing import Any

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file='.env', env_file_encoding='utf-8', extra='ignore'
    )

    database_url: str | None = None

    postgres_host: str | None = None
    postgres_port: int = 5432
    postgres_username: str | None = None
    postgres_password: str | None = None
    postgres_database_name: str | None = None

    events_provider_base_url: str
    events_provider_api_key: str
    sync_interval_seconds: int = 86400
    first_sync_changed_at: str = '2000-01-01'
    seats_cache_ttl_seconds: int = 30

    @model_validator(mode='before')
    @classmethod
    def build_database_url(cls, data: Any) -> Any:
        if (
            isinstance(data, dict)
            and not data.get('database_url')
            and data.get('postgres_host')
        ):
            data['database_url'] = str(
                URL.create(
                    'postgresql+asyncpg',
                    username=data.get('postgres_username'),
                    password=data.get('postgres_password'),
                    host=data.get('postgres_host'),
                    port=data.get('postgres_port'),
                    database=data.get('postgres_database_name'),
                )
            )
        return data


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
