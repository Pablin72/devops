"""CLI helper to mint a unique HS256 JWT for POST /DevOps requests."""

from __future__ import annotations

import argparse
import os
import sys
import time
import uuid

import jwt


def build_token(*, secret: str, issuer: str, audience: str, ttl_seconds: int) -> str:
    """Create a signed JWT containing a unique UUIDv4 jti claim."""
    if len(secret) < 32:
        raise ValueError("JWT_SECRET must be at least 32 characters long.")
    if ttl_seconds <= 0:
        raise ValueError("TTL must be a positive integer.")

    now = int(time.time())
    payload = {
        "jti": str(uuid.uuid4()),
        "iat": now,
        "exp": now + ttl_seconds,
        "iss": issuer,
        "aud": audience,
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate a unique JWT for /DevOps.")
    parser.add_argument(
        "--ttl",
        type=int,
        default=int(os.environ.get("JWT_TTL_SECONDS", "300")),
        help="Token lifetime in seconds (default: JWT_TTL_SECONDS or 300).",
    )
    parser.add_argument(
        "--issuer",
        default=os.environ.get("JWT_ISSUER", "devops-service"),
        help="JWT issuer claim (default: JWT_ISSUER or devops-service).",
    )
    parser.add_argument(
        "--audience",
        default=os.environ.get("JWT_AUDIENCE", "devops-clients"),
        help="JWT audience claim (default: JWT_AUDIENCE or devops-clients).",
    )
    args = parser.parse_args(argv)

    secret = os.environ.get("JWT_SECRET", "")
    if not secret:
        print("ERROR: JWT_SECRET environment variable is required.", file=sys.stderr)
        return 1

    token = build_token(
        secret=secret,
        issuer=args.issuer,
        audience=args.audience,
        ttl_seconds=args.ttl,
    )
    print(token)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
