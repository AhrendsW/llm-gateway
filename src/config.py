"""Application settings loaded from environment variables."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Gateway configuration via environment variables."""

    GOOGLE_API_KEY: str = ""
    DEFAULT_MODEL: str = "gemini-2.0-flash"
    REDIS_URL: str = "redis://localhost:6379"
    RATE_LIMIT_RPM: int = 60
    API_KEYS: list[str] = []
    FALLBACK_MODELS: list[str] = []
    CACHE_TTL: int = 3600

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    @classmethod
    def _parse_comma_separated(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, list):
            return v
        if not v:
            return []
        return [item.strip() for item in v.split(",") if item.strip()]

    def model_post_init(self, __context: object) -> None:
        """Parse comma-separated values after init."""
        if isinstance(self.API_KEYS, str):
            object.__setattr__(self, "API_KEYS", self._parse_comma_separated(self.API_KEYS))
        if isinstance(self.FALLBACK_MODELS, str):
            object.__setattr__(
                self, "FALLBACK_MODELS", self._parse_comma_separated(self.FALLBACK_MODELS)
            )


def get_settings() -> Settings:
    """Create and return application settings."""
    return Settings()
