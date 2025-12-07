from __future__ import annotations

from functools import lru_cache
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "LoRa Dashboard"
    debug: bool = False

    database_url: str = "sqlite+aiosqlite:///lora.db"

    anthropic_api_key: str = ""
    llm_model: str = "claude-3-5-sonnet-20241022"

    # Anomaly detection
    anomaly_check_interval: int = 300  # seconds
    anomaly_lookback_hours: int = 24
    anomaly_threshold_temp: float = 5.0  # degrees deviation
    anomaly_threshold_humidity: float = 15.0

    model_config = {"env_file": ".env", "extra": "ignore"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
