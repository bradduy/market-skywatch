from __future__ import annotations
from pydantic_settings import BaseSettings
from pydantic import field_validator
from typing import List

class Settings(BaseSettings):
    ssi_username: str = ""
    ssi_password: str = ""
    fred_api_key: str = ""
    eia_api_key: str = ""
    etherscan_api_key: str = ""
    llm_provider: str = "anthropic"
    llm_api_key: str = ""
    llm_model: str = "claude-sonnet-4-6"
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    discord_webhook_url: str = ""
    port: int = 8000
    sweep_interval_minutes: int = 15
    price_refresh_seconds: int = 60
    crypto_watchlist: List[str] = ["BTC", "ETH", "BNB", "SOL", "XRP"]
    vn30_watchlist: List[str] = ["VIC", "VHM", "HPG", "VCB", "TCB", "MWG", "VNM", "FPT"]

    @field_validator("crypto_watchlist", "vn30_watchlist", mode="before")
    @classmethod
    def parse_csv(cls, v):
        if isinstance(v, str):
            return [x.strip() for x in v.split(",") if x.strip()]
        return v

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

settings = Settings()
