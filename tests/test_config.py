"""Tests for application configuration."""

from __future__ import annotations

from src.config import Settings, get_settings


class TestDefaultSettings:
    """Test that default setting values are sensible."""

    def test_default_model(self) -> None:
        s = Settings()
        assert s.DEFAULT_MODEL == "gemini-2.0-flash"

    def test_default_rate_limit(self) -> None:
        s = Settings()
        assert s.RATE_LIMIT_RPM == 60

    def test_default_cache_ttl(self) -> None:
        s = Settings()
        assert s.CACHE_TTL == 3600

    def test_default_redis_url(self) -> None:
        s = Settings()
        assert s.REDIS_URL == "redis://localhost:6379"

    def test_default_api_keys_empty(self) -> None:
        s = Settings()
        assert s.API_KEYS == []

    def test_default_fallback_models_empty(self) -> None:
        s = Settings()
        assert s.FALLBACK_MODELS == []

    def test_default_google_api_key_empty(self) -> None:
        s = Settings()
        assert s.GOOGLE_API_KEY == ""


class TestApiKeysParsing:
    """API_KEYS accepts list inputs and _parse_comma_separated handles strings."""

    def test_list_input_unchanged(self) -> None:
        s = Settings(API_KEYS=["key1", "key2"])
        assert s.API_KEYS == ["key1", "key2"]

    def test_empty_list_input(self) -> None:
        s = Settings(API_KEYS=[])
        assert s.API_KEYS == []

    def test_single_key_list(self) -> None:
        s = Settings(API_KEYS=["only-one"])
        assert s.API_KEYS == ["only-one"]

    def test_multiple_keys_preserved(self) -> None:
        s = Settings(API_KEYS=["a", "b", "c"])
        assert len(s.API_KEYS) == 3


class TestFallbackModelsParsing:
    """FALLBACK_MODELS accepts list inputs."""

    def test_list_input_unchanged(self) -> None:
        s = Settings(FALLBACK_MODELS=["gemini-1.5-flash", "gemini-1.5-pro"])
        assert s.FALLBACK_MODELS == ["gemini-1.5-flash", "gemini-1.5-pro"]

    def test_empty_list_input(self) -> None:
        s = Settings(FALLBACK_MODELS=[])
        assert s.FALLBACK_MODELS == []


class TestParseCommaSeparated:
    """Test the _parse_comma_separated classmethod directly."""

    def test_string_input(self) -> None:
        result = Settings._parse_comma_separated("a,b,c")
        assert result == ["a", "b", "c"]

    def test_string_with_spaces(self) -> None:
        result = Settings._parse_comma_separated("a , b , c")
        assert result == ["a", "b", "c"]

    def test_empty_string(self) -> None:
        result = Settings._parse_comma_separated("")
        assert result == []

    def test_list_passthrough(self) -> None:
        result = Settings._parse_comma_separated(["x", "y"])
        assert result == ["x", "y"]

    def test_single_item(self) -> None:
        result = Settings._parse_comma_separated("only")
        assert result == ["only"]

    def test_trailing_comma(self) -> None:
        result = Settings._parse_comma_separated("a,b,")
        assert result == ["a", "b"]

    def test_only_commas(self) -> None:
        result = Settings._parse_comma_separated(",,,")
        assert result == []

    def test_whitespace_only(self) -> None:
        result = Settings._parse_comma_separated("  ,  ,  ")
        assert result == []


class TestSettingsCustomValues:
    """Settings with custom (non-default) values."""

    def test_custom_google_api_key(self) -> None:
        s = Settings(GOOGLE_API_KEY="my-key-123")
        assert s.GOOGLE_API_KEY == "my-key-123"

    def test_custom_rate_limit(self) -> None:
        s = Settings(RATE_LIMIT_RPM=120)
        assert s.RATE_LIMIT_RPM == 120

    def test_custom_cache_ttl(self) -> None:
        s = Settings(CACHE_TTL=60)
        assert s.CACHE_TTL == 60

    def test_custom_default_model(self) -> None:
        s = Settings(DEFAULT_MODEL="gemini-1.5-pro")
        assert s.DEFAULT_MODEL == "gemini-1.5-pro"


class TestGetSettings:
    """get_settings factory."""

    def test_returns_settings_instance(self) -> None:
        s = get_settings()
        assert isinstance(s, Settings)
