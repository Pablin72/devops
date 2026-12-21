"""Shared pytest fixtures for unit and integration tests."""

from __future__ import annotations

import pytest

TEST_API_KEY = "unit-test-api-key-not-a-real-secret"
TEST_JWT_SECRET = "unit-test-jwt-secret-key-at-least-32-bytes-long!"
TEST_JWT_ISSUER = "devops-service-test"
TEST_JWT_AUDIENCE = "devops-clients-test"


@pytest.fixture
def base_env(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    """Provide clean, deterministic environment variables for testing."""
    env = {
        "DEVOPS_API_KEY": TEST_API_KEY,
        "JWT_SECRET": TEST_JWT_SECRET,
        "JWT_ALGORITHM": "HS256",
        "JWT_ISSUER": TEST_JWT_ISSUER,
        "JWT_AUDIENCE": TEST_JWT_AUDIENCE,
        "JWT_TTL_SECONDS": "300",
        "ROTATE_JWT_HEADER": "true",
        "TOKEN_STORE_BACKEND": "memory",
        "AZURE_TABLE_NAME": "usedjtis",
        "AZURE_TABLE_CONNECTION_STRING": "",
        "AZURE_TABLE_ACCOUNT_URL": "",
        "ORIGIN_VERIFY_HEADER": "",
        "ORIGIN_VERIFY_SECRET": "",
        "LOG_LEVEL": "WARNING",
    }
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    return env
