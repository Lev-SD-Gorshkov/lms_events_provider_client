from functools import lru_cache
from typing import Any
from urllib.parse import urlparse, urlunparse

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file='.env', env_file_encoding='utf-8', extra='ignore'
    )

    database_url: str = ''

    postgres_host: str | None = None
    postgres_port: int = 5432
    postgres_username: str | None = None
    postgres_password: str | None = None
    postgres_database_name: str | None = None
    postgres_connection_string: str | None = None

    events_provider_base_url: str = ''
    events_provider_api_key: str = ''
    sync_interval_seconds: int = 86400
    first_sync_changed_at: str = '2000-01-01'
    seats_cache_ttl_seconds: int = 30

    @model_validator(mode='before')
    @classmethod
    def build_database_url(cls, data: Any) -> Any:
        if not isinstance(data, dict) or data.get('database_url'):
            return data
        conn = data.get('postgres_connection_string')
        if conn:
            parsed = urlparse(conn)
            data['database_url'] = urlunparse(
                parsed._replace(scheme='postgresql+asyncpg')
            )
            return data
        if data.get('postgres_host'):
            data['database_url'] = URL.create(
                'postgresql+asyncpg',
                username=data.get('postgres_username'),
                password=data.get('postgres_password'),
                host=data.get('postgres_host'),
                port=data.get('postgres_port'),
                database=data.get('postgres_database_name'),
            ).render_as_string(hide_password=False)
        return data

    @model_validator(mode='after')
    def require_database_url(self) -> 'Settings':
        if not self.database_url:
            raise ValueError(
                'database_url не задан: укажите DATABASE_URL '
                'или POSTGRES_CONNECTION_STRING / POSTGRES_HOST'
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
