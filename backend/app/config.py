from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./procure_resolve.db"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:43173"
    agent_provider: str = "mock"
    openai_model: str = "gpt-5-mini"
    demo_mode: bool = True
    gateway_auth_mode: str = "demo-service"
    gateway_service_key: str = "procure-resolve-demo-gateway"
    gateway_buyer_email: str = "maya.chen@procure-resolve.demo"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def allowed_origins(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
