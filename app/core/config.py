from functools import lru_cache
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    app_name: str = 'RosterIQ'
    app_env: str = 'development'
    database_url: str = 'sqlite:///./rosteriq.db'
    secret_key: str = 'local-only-change-this-before-deployment'
    admin_password: str = ''
    groq_api_key: str = ''
    groq_model: str = 'llama-3.3-70b-versatile'
    solver_timeout_seconds: float = Field(default=30, ge=0, le=120)
    auto_seed: bool = True
    cookie_secure: bool = False
    allowed_hosts: str = 'localhost,127.0.0.1,testserver'

    @model_validator(mode='after')
    def production_settings(self):
        if self.database_url.startswith('postgres://'):
            self.database_url = self.database_url.replace('postgres://', 'postgresql+psycopg://', 1)
        elif self.database_url.startswith('postgresql://'):
            self.database_url = self.database_url.replace('postgresql://', 'postgresql+psycopg://', 1)
        if self.app_env == 'production':
            if not self.database_url.startswith('postgresql+'):
                raise ValueError('Production requires PostgreSQL')
            if len(self.secret_key) < 32 or self.secret_key.startswith(('local-only', 'replace-')):
                raise ValueError('Configure a random SECRET_KEY of at least 32 characters')
            if len(self.admin_password) < 12:
                raise ValueError('Configure ADMIN_PASSWORD with at least 12 characters')
            if not self.cookie_secure:
                raise ValueError('Production requires COOKIE_SECURE=true and HTTPS')
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
