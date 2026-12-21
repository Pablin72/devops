"""End-to-end smoke tests executed against a live deployed /DevOps endpoint."""

from __future__ import annotations

import os

import httpx
import pytest

from scripts.generate_jwt import build_token

SAMPLE_PAYLOAD = {
    "message": "This is a test",
    "to": "Juan Perez",
    "from": "Rita Asturia",
    "timeToLifeSec": 45,
}


def _env(name: str, default: str | None = None) -> str:
    value = os.environ.get(name, default)
    if not value:
        raise RuntimeError(f"Environment variable {name} is required for smoke tests.")
    return value


@pytest.mark.smoke
def test_live_devops_contract_and_replay_protection() -> None:
    base_url = _env("BASE_URL").rstrip("/")
    api_key = _env("DEVOPS_API_KEY")
    jwt_secret = _env("JWT_SECRET")
    issuer = _env("JWT_ISSUER", "devops-service")
    audience = _env("JWT_AUDIENCE", "devops-clients")
    # APIM Consumption_0 cold starts can take ~25-35s after idle or fresh deploys.
    timeout_seconds = float(os.environ.get("SMOKE_TIMEOUT_SECONDS", "60"))

    token = build_token(
        secret=jwt_secret,
        issuer=issuer,
        audience=audience,
        ttl_seconds=120,
    )
    headers = {
        "X-Parse-REST-API-Key": api_key,
        "X-JWT-KWY": token,
        "Content-Type": "application/json",
    }

    with httpx.Client(base_url=base_url, timeout=timeout_seconds) as client:
        ok = client.post("/DevOps", headers=headers, json=SAMPLE_PAYLOAD)
        assert ok.status_code == 200, ok.text
        assert ok.json() == {"message": "Hello Juan Perez your message will be sent"}

        replayed = client.post("/DevOps", headers=headers, json=SAMPLE_PAYLOAD)
        assert replayed.status_code == 409
        assert replayed.text == "ERROR"

        for method in ("GET", "PUT", "DELETE"):
            bad_method = client.request(method, "/DevOps")
            assert bad_method.status_code == 405
            assert bad_method.text == "ERROR"

        bad_key = client.post(
            "/DevOps",
            headers={
                "X-Parse-REST-API-Key": "invalid-api-key",
                "X-JWT-KWY": build_token(
                    secret=jwt_secret,
                    issuer=issuer,
                    audience=audience,
                    ttl_seconds=120,
                ),
            },
            json=SAMPLE_PAYLOAD,
        )
        assert bad_key.status_code in (401, 403)
