"""
StartupLens — Central configuration via environment variables.
All secrets are loaded from .env — never hardcoded.
"""

import os
from functools import lru_cache
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # App
    app_name: str = "StartupLens API"
    app_version: str = "0.1.0"
    debug: bool = False
    log_level: str = "INFO"

    # API Keys
    tavily_api_key: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""

    # LLM config
    llm_provider: str = "openai"          # "openai" | "anthropic"
    llm_model: str = "gpt-4o-mini"
    llm_temperature: float = 0.2
    llm_max_tokens: int = 4096

    # Tavily
    tavily_max_results: int = 5
    tavily_search_depth: str = "advanced"  # "basic" | "advanced"

    # Bitcoin anchor (mock for Phase 1)
    btc_mock_mode: bool = True
    btc_network: str = "mainnet"           # "mainnet" | "testnet"
    btc_node_url: str = ""
    btc_wallet_wif: str = ""

    # Security
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:8501"]
    api_rate_limit: int = 60               # requests per minute per IP
    max_input_length: int = 500            # max startup name/URL chars

    # Logging
    log_dir: str = "/mnt/efs/spaces/ee4b860f-ae06-4540-8d39-1c7b557cf739/7fa26f1c-6206-4a0a-b005-84b135691aff/logs"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    """Cached settings singleton."""
    return Settings()
