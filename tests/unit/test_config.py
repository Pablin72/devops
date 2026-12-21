"""Unit tests for service configuration (TDD Red phase)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from devops_service.config import Settings
from tests.conftest import TEST_API_KEY, TEST_JWT_AUDIENCE, TEST_JWT_ISSUER, TEST_JWT_SECRET


@pytest.mark.unit
def test_settings_loads_from_environment(base_env: dict[str, str]) -> None:
    settings = Settings()
    assert settings.devops_api_key.get_secret_value() == TEST_API_KEY
    assert settings.jwt_secret.get_secret_value() == TEST_JWT_SECRET
    assert settings.jwt_algorithm == "HS256"
    assert settings.jwt_issuer == TEST_JWT_ISSUER
    assert settings.jwt_audience == TEST_JWT_AUDIENCE
    assert settings.jwt_ttl_seconds == 300
    assert settings.rotate_jwt_header is True
    assert settings.token_store_backend == "memory"


@pytest.mark.unit
def test_settings_requires_api_key_and_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DEVOPS_API_KEY", raising=False)
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.unit
def test_settings_rejects_short_jwt_secret(
    base_env: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("JWT_SECRET", "too-short")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.unit
def test_settings_rejects_invalid_token_store_backend(
    base_env: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TOKEN_STORE_BACKEND", "unsupported")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.unit
def test_settings_requires_azure_target_when_backend_is_azure_table(
    base_env: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TOKEN_STORE_BACKEND", "azure_table")
    monkeypatch.setenv("AZURE_TABLE_CONNECTION_STRING", "")
    monkeypatch.setenv("AZURE_TABLE_ACCOUNT_URL", "")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


@pytest.mark.unit
def test_settings_accepts_azure_table_with_account_url(
    base_env: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TOKEN_STORE_BACKEND", "azure_table")
    monkeypatch.setenv("AZURE_TABLE_ACCOUNT_URL", "https://example.table.core.windows.net")
    settings = Settings(_env_file=None)
    assert settings.token_store_backend == "azure_table"
    assert settings.azure_table_account_url == "https://example.table.core.windows.net"


@pytest.mark.unit
def test_settings_rejects_partial_origin_verify_config(
    base_env: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ORIGIN_VERIFY_HEADER", "X-Origin-Verify")
    monkeypatch.setenv("ORIGIN_VERIFY_SECRET", "")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
