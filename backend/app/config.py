from functools import lru_cache
from pathlib import Path
from typing import List
from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "SupplyChain IQ"
    APP_ENV: str = "development"
    DEBUG: bool = True

    MYSQL_HOST: str = "localhost"
    MYSQL_PORT: int = 3306
    MYSQL_USER: str = "root"
    MYSQL_PASSWORD: str = ""
    MYSQL_DATABASE: str = "supplychain_iq"
    DATABASE_URL: str | None = None

    JWT_SECRET_KEY: str = "dev-only-supplychain-iq-change-in-production-9f8a7b6c5d4e"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720

    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    ARTIFACTS_DIR: str = "artifacts"
    DATASETS_DIR: str = "datasets"

    @property
    def sqlalchemy_database_uri(self) -> str:
        if self.DATABASE_URL:
            url = self.DATABASE_URL.strip()
            if url.startswith("mysql://"):
                return "mysql+pymysql://" + url[len("mysql://") :]
            if url.startswith("postgres://"):
                return "postgresql+psycopg2://" + url[len("postgres://") :]
            if url.startswith("postgresql://"):
                return "postgresql+psycopg2://" + url[len("postgresql://") :]
            return url
        user = quote_plus(self.MYSQL_USER)
        password = quote_plus(self.MYSQL_PASSWORD)
        auth = f"{user}:{password}" if self.MYSQL_PASSWORD else user
        return (
            f"mysql+pymysql://{auth}@{self.MYSQL_HOST}:{self.MYSQL_PORT}"
            f"/{self.MYSQL_DATABASE}?charset=utf8mb4"
        )

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def artifacts_path(self) -> Path:
        p = Path(self.ARTIFACTS_DIR)
        return p if p.is_absolute() else BASE_DIR / p

    @property
    def datasets_path(self) -> Path:
        p = Path(self.DATASETS_DIR)
        return p if p.is_absolute() else BASE_DIR / p


@lru_cache
def get_settings() -> Settings:
    return Settings()
