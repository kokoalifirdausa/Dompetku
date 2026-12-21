"""Konfigurasi utama aplikasi Receh berbasis file .env."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Root proyek: .../receh
ROOT_DIR = Path(__file__).resolve().parents[3]
DATA_DIR = ROOT_DIR / "data"
RECEIPTS_DIR = DATA_DIR / "receipts"
BACKUPS_DIR = ROOT_DIR / "backups"
DEFAULT_DB_PATH = DATA_DIR / "receh.db"


class Settings(BaseSettings):
    """Pengaturan yang dibaca dari environment variable atau file .env."""

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / "backend" / ".env"), str(ROOT_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    telegram_bot_token: str = ""
    telegram_allowed_user_id: int = 0
    web_pin: str = ""
    secret_key: str = "dev-only-secret-change-in-env"
    database_url: str = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
    timezone: str = "Asia/Jakarta"
    app_env: str = "development"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def resolved_database_url(self) -> str:
        """Pastikan path SQLite relatif selalu mengarah ke root proyek."""
        if self.database_url.startswith("sqlite:///"):
            raw_path = self.database_url.replace("sqlite:///", "", 1)
            if raw_path == ":memory:":
                return self.database_url
            path = Path(raw_path)
            if not path.is_absolute():
                backend_dir = ROOT_DIR / "backend"
                path = (backend_dir / path).resolve()
            path.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{path.as_posix()}"
        return self.database_url

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
