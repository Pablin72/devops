"""Unit tests for the JWT generator CLI script (TDD Red phase)."""

from __future__ import annotations

import jwt
import pytest
from scripts.generate_jwt import build_token

from tests.conftest import TEST_JWT_AUDIENCE, TEST_JWT_ISSUER, TEST_JWT_SECRET


@pytest.mark.unit
def test_build_token_generates_unique_valid_jwt() -> None:
    tok1 = build_token(
        secret=TEST_JWT_SECRET,
        issuer=TEST_JWT_ISSUER,
        audience=TEST_JWT_AUDIENCE,
        ttl_seconds=120,
    )
    tok2 = build_token(
        secret=TEST_JWT_SECRET,
        issuer=TEST_JWT_ISSUER,
        audience=TEST_JWT_AUDIENCE,
        ttl_seconds=120,
    )
    assert tok1 != tok2
    decoded1 = jwt.decode(
        tok1,
        TEST_JWT_SECRET,
        algorithms=["HS256"],
        issuer=TEST_JWT_ISSUER,
        audience=TEST_JWT_AUDIENCE,
    )
    decoded2 = jwt.decode(
        tok2,
        TEST_JWT_SECRET,
        algorithms=["HS256"],
        issuer=TEST_JWT_ISSUER,
        audience=TEST_JWT_AUDIENCE,
    )
    assert decoded1["jti"] != decoded2["jti"]
    assert decoded1["exp"] - decoded1["iat"] == 120


@pytest.mark.unit
def test_build_token_rejects_short_secret() -> None:
    with pytest.raises(ValueError, match="32"):
        build_token(secret="short", issuer="i", audience="a", ttl_seconds=60)


@pytest.mark.unit
def test_cli_main_prints_token(
    base_env: dict[str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    from scripts.generate_jwt import main

    exit_code = main(["--ttl", "90"])
    assert exit_code == 0
    token = capsys.readouterr().out.strip()
    decoded = jwt.decode(
        token,
        TEST_JWT_SECRET,
        algorithms=["HS256"],
        issuer=TEST_JWT_ISSUER,
        audience=TEST_JWT_AUDIENCE,
    )
    assert decoded["jti"]
