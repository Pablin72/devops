"""API Key, origin verification, and JWT authentication helpers."""

from __future__ import annotations

import hmac
import time
import uuid
from dataclasses import dataclass

import jwt

from devops_service.config import Settings

API_KEY_HEADER = "X-Parse-REST-API-Key"
JWT_HEADER = "X-JWT-KWY"


class AuthenticationError(Exception):
    """Raised when API key, origin header, or JWT validation fails."""


@dataclass(frozen=True, slots=True)
class VerifiedJWT:
    """Validated claims extracted from an inbound JWT."""

    jti: str
    expires_at: int


def verify_api_key(candidate: str | None, settings: Settings) -> None:
    """Verify the inbound API key using constant-time comparison."""
    expected = settings.devops_api_key.get_secret_value()
    if not candidate or not hmac.compare_digest(candidate, expected):
        raise AuthenticationError("Invalid or missing API key.")


def verify_origin_header(candidate: str | None, settings: Settings) -> None:
    """Verify the optional reverse-proxy origin verification header when enabled."""
    if not settings.origin_verify_header.strip():
        return
    expected = settings.origin_verify_secret.get_secret_value()
    if not candidate or not hmac.compare_digest(candidate, expected):
        raise AuthenticationError("Invalid or missing origin verification header.")


def create_jwt(settings: Settings, *, ttl_seconds: int | None = None) -> str:
    """Mint a signed JWT with a unique UUIDv4 jti claim for a single transaction."""
    ttl = ttl_seconds if ttl_seconds is not None else settings.jwt_ttl_seconds
    now = int(time.time())
    payload = {
        "jti": str(uuid.uuid4()),
        "iat": now,
        "exp": now + ttl,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }
    return jwt.encode(
        payload,
        settings.jwt_secret.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


def verify_jwt(token: str | None, settings: Settings) -> VerifiedJWT:
    """Validate JWT signature, issuer, audience, expiry, and mandatory jti claim."""
    if not token or not token.strip():
        raise AuthenticationError("Missing JWT token.")

    try:
        decoded = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            options={"require": ["jti", "exp", "iat"]},
        )
    except jwt.PyJWTError as exc:
        raise AuthenticationError("Invalid or expired JWT token.") from exc

    jti = decoded.get("jti")
    exp = decoded.get("exp")
    if not isinstance(jti, str) or not jti.strip():
        raise AuthenticationError("JWT jti claim must be a non-empty string.")
    if not isinstance(exp, int):
        raise AuthenticationError("JWT exp claim must be an integer timestamp.")

    return VerifiedJWT(jti=jti, expires_at=exp)
