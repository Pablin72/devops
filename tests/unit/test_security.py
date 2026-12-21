"""Unit tests for API Key and JWT authentication helpers (TDD Red phase)."""

from __future__ import annotations

import time

import jwt
import pytest

from devops_service.config import Settings
from devops_service.security import (
    AuthenticationError,
    create_jwt,
    verify_api_key,
    verify_jwt,
    verify_origin_header,
)
from tests.conftest import TEST_API_KEY, TEST_JWT_AUDIENCE, TEST_JWT_ISSUER, TEST_JWT_SECRET


@pytest.mark.unit
def test_verify_api_key_accepts_valid_key(base_env: dict[str, str]) -> None:
    settings = Settings(_env_file=None)
    verify_api_key(TEST_API_KEY, settings)


@pytest.mark.unit
@pytest.mark.parametrize("candidate", [None, "", "wrong-key", TEST_API_KEY + "x"])
def test_verify_api_key_rejects_missing_or_wrong_key(
    base_env: dict[str, str], candidate: str | None
) -> None:
    settings = Settings(_env_file=None)
    with pytest.raises(AuthenticationError):
        verify_api_key(candidate, settings)


@pytest.mark.unit
def test_create_jwt_generates_unique_jti_per_call(base_env: dict[str, str]) -> None:
    settings = Settings(_env_file=None)
    token_a = create_jwt(settings)
    token_b = create_jwt(settings)
    assert token_a != token_b

    claims_a = verify_jwt(token_a, settings)
    claims_b = verify_jwt(token_b, settings)
    assert claims_a.jti != claims_b.jti
    assert claims_a.expires_at > int(time.time())


@pytest.mark.unit
def test_verify_jwt_rejects_missing_token(base_env: dict[str, str]) -> None:
    settings = Settings(_env_file=None)
    with pytest.raises(AuthenticationError):
        verify_jwt(None, settings)


@pytest.mark.unit
def test_verify_jwt_rejects_wrong_signature(base_env: dict[str, str]) -> None:
    settings = Settings(_env_file=None)
    now = int(time.time())
    forged = jwt.encode(
        {
            "jti": "forged-jti",
            "iat": now,
            "exp": now + 300,
            "iss": TEST_JWT_ISSUER,
            "aud": TEST_JWT_AUDIENCE,
        },
        "another-secret-that-is-also-at-least-32-bytes!",
        algorithm="HS256",
    )
    with pytest.raises(AuthenticationError):
        verify_jwt(forged, settings)


@pytest.mark.unit
def test_verify_jwt_rejects_expired_token(base_env: dict[str, str]) -> None:
    settings = Settings(_env_file=None)
    now = int(time.time())
    expired = jwt.encode(
        {
            "jti": "expired-jti",
            "iat": now - 600,
            "exp": now - 10,
            "iss": TEST_JWT_ISSUER,
            "aud": TEST_JWT_AUDIENCE,
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    with pytest.raises(AuthenticationError):
        verify_jwt(expired, settings)


@pytest.mark.unit
def test_verify_jwt_rejects_missing_jti(base_env: dict[str, str]) -> None:
    settings = Settings(_env_file=None)
    now = int(time.time())
    without_jti = jwt.encode(
        {
            "iat": now,
            "exp": now + 300,
            "iss": TEST_JWT_ISSUER,
            "aud": TEST_JWT_AUDIENCE,
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    with pytest.raises(AuthenticationError):
        verify_jwt(without_jti, settings)


@pytest.mark.unit
def test_verify_jwt_rejects_wrong_issuer_or_audience(base_env: dict[str, str]) -> None:
    settings = Settings(_env_file=None)
    now = int(time.time())
    bad_iss = jwt.encode(
        {
            "jti": "bad-iss-jti",
            "iat": now,
            "exp": now + 300,
            "iss": "other-issuer",
            "aud": TEST_JWT_AUDIENCE,
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    with pytest.raises(AuthenticationError):
        verify_jwt(bad_iss, settings)


@pytest.mark.unit
def test_verify_jwt_rejects_none_algorithm(base_env: dict[str, str]) -> None:
    settings = Settings(_env_file=None)
    now = int(time.time())
    unsigned = jwt.encode(
        {
            "jti": "unsigned-jti",
            "iat": now,
            "exp": now + 300,
            "iss": TEST_JWT_ISSUER,
            "aud": TEST_JWT_AUDIENCE,
        },
        key="",
        algorithm="none",
    )
    with pytest.raises(AuthenticationError):
        verify_jwt(unsigned, settings)


@pytest.mark.unit
def test_verify_origin_header_when_configured(
    base_env: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ORIGIN_VERIFY_HEADER", "X-Origin-Verify")
    monkeypatch.setenv("ORIGIN_VERIFY_SECRET", "expected-origin-secret")
    settings = Settings(_env_file=None)

    verify_origin_header("expected-origin-secret", settings)
    with pytest.raises(AuthenticationError):
        verify_origin_header("wrong-origin-secret", settings)
    with pytest.raises(AuthenticationError):
        verify_origin_header(None, settings)


@pytest.mark.unit
def test_verify_origin_header_is_noop_when_unconfigured(base_env: dict[str, str]) -> None:
    settings = Settings(_env_file=None)
    verify_origin_header(None, settings)


@pytest.mark.unit
@pytest.mark.parametrize("bad_jti", ["", "   ", 123])
def test_verify_jwt_rejects_invalid_jti_claim(base_env: dict[str, str], bad_jti: object) -> None:
    settings = Settings(_env_file=None)
    now = int(time.time())
    token = jwt.encode(
        {
            "jti": bad_jti,
            "iat": now,
            "exp": now + 300,
            "iss": TEST_JWT_ISSUER,
            "aud": TEST_JWT_AUDIENCE,
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    with pytest.raises(AuthenticationError):
        verify_jwt(token, settings)


@pytest.mark.unit
def test_verify_jwt_rejects_non_int_exp_claim(base_env: dict[str, str]) -> None:
    settings = Settings(_env_file=None)
    now = int(time.time())
    token = jwt.encode(
        {
            "jti": "valid-jti",
            "iat": now,
            "exp": float(now + 300),
            "iss": TEST_JWT_ISSUER,
            "aud": TEST_JWT_AUDIENCE,
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    with pytest.raises(AuthenticationError):
        verify_jwt(token, settings)
