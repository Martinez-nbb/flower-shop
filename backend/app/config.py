from __future__ import annotations

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(BASE_DIR / ".env", BASE_DIR.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/flower_shop",
        description="Строка подключения к PostgreSQL",
    )
    secret_key: str = Field(
        default="dev-secret-change-me-please-32-bytes-minimum",
        description="Ключ подписи сессионной cookie",
    )
    session_max_age: int = 8 * 60 * 60
    cookie_secure: bool = False

    admin_email: str = "admin@flowershop.ru"
    admin_password: str = "Admin12345!"
    user_email: str = "seller@flowershop.ru"
    user_password: str = "Seller12345!"

    generate_bulk: bool = False
    frontend_dist: Path = BASE_DIR.parent / "frontend" / "dist"
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]


settings = Settings()
