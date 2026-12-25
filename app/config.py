from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "NOVA FORGE Store"
    database_url: str = "sqlite:///./data/store.db"
    storage_dir: Path = Path("./data")
    admin_token: str = "change-me-now"
    public_base_url: str = "http://127.0.0.1:8000"
    telegram_bot_token: str = ""
    telegram_channel_id: str = ""
    telegram_request_url: str = "https://t.me/to6support13BOT?start=request"
    max_apk_mb: int = 80

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def ensure_dirs(self) -> None:
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        for child in ("apks", "icons", "screenshots"):
            (self.storage_dir / child).mkdir(parents=True, exist_ok=True)

    @property
    def max_apk_bytes(self) -> int:
        return self.max_apk_mb * 1024 * 1024
