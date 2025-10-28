from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    ws_url: str = Field(
        default="wss://stream.binance.com:9443/ws", description="WebSocket URL"
    )
    symbols: str = Field(
        description="Trading pairs to subscribe to (comma-separated)",
    )

    def get_symbols_list(self) -> List[str]:
        return [s.strip() for s in self.symbols.split(",") if s.strip()]

    reconnect_base_delay: float = Field(
        default=1.0, description="Base delay for exponential backoff in seconds"
    )
    reconnect_max_delay: float = Field(default=60.0)
    reconnect_jitter: float = Field(default=0.5)

    queue_max_size: int = Field(
        default=1000, description="Maximum size of message queues"
    )

    health_check_timeout: int = Field(default=30)

    log_level: str = Field(default="INFO")

    allowed_origins: list[str] = [
        "http://localhost:8000",
    ]

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)


settings = Settings()
