"""Application configuration."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Lumina runtime settings."""

    mimo_api_key: str = "demo-key"
    mimo_base_url: str = "https://api.xiaomimimo.com/v1"
    mimo_model: str = "mimo-v2.5-pro"

    depth: str = "standard"  # quick | standard | deep
    max_sources_per_subq: int = 5
    daily_token_budget: int = 5_000_000

    cors_origins: str = "*"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()


# Depth presets — controls how token-heavy each run is
DEPTH_PRESETS = {
    "quick": {
        "subquestions": 4,
        "sources_per_subq": 3,
        "narrator_max_tokens": 1800,
        "validator_enabled": False,
    },
    "standard": {
        "subquestions": 7,
        "sources_per_subq": 5,
        "narrator_max_tokens": 3500,
        "validator_enabled": True,
    },
    "deep": {
        "subquestions": 10,
        "sources_per_subq": 8,
        "narrator_max_tokens": 5500,
        "validator_enabled": True,
    },
}
