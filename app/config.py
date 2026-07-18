from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    bot_token: str
    channel_id: int

    yookassa_shop_id: str
    yookassa_secret_key: str

    # Публичный HTTPS-адрес, под которым отдаётся веб-часть (страница оплаты + вебхук).
    # Пример: https://pay.example.com
    public_base_url: str

    web_host: str = "0.0.0.0"
    web_port: int = 8080

    database_url: str = "sqlite+aiosqlite:///./data/bot.db"

    # Сколько дней до окончания подписки слать предупреждение.
    warn_before_days: int = 3

    # Как часто (в минутах) запускать проверки планировщика.
    scheduler_interval_minutes: int = 30


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
