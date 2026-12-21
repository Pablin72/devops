"""Integration tests validating the exact /DevOps HTTP contract (TDD Red phase)."""

from __future__ import annotations

import asyncio

import httpx
import pytest

from devops_service.config import Settings
from devops_service.main import create_app
from devops_service.security import (
    API_KEY_HEADER,
    JWT_HEADER,
    create_jwt,
    verify_jwt,
)
from tests.conftest import TEST_API_KEY

VALID_PAYLOAD = {
    "message": "This is a test",
    "to": "Juan Perez",
    "from": "Rita Asturia",
    "timeToLifeSec": 45,
}


def _make_client(settings: Settings) -> httpx.AsyncClient:
    app = create_app(settings)
    transport = httpx.ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url="https://testserver")


@pytest.mark.integration
async def test_post_devops_returns_exact_json_and_rotates_jwt(
    base_env: dict[str, str],
) -> None:
    settings = Settings(_env_file=None)
    token = create_jwt(settings)
    async with _make_client(settings) as client:
        response = await client.post(
            "/DevOps",
            headers={API_KEY_HEADER: TEST_API_KEY, JWT_HEADER: token},
            json=VALID_PAYLOAD,
        )

    assert response.status_code == 200
    assert response.json() == {"message": "Hello Juan Perez your message will be sent"}
    rotated_jwt = response.headers.get(JWT_HEADER)
    assert rotated_jwt is not None
    assert rotated_jwt != token
    assert verify_jwt(rotated_jwt, settings).jti != verify_jwt(token, settings).jti


@pytest.mark.integration
async def test_post_devops_without_jwt_rotation_header(
    base_env: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ROTATE_JWT_HEADER", "false")
    settings = Settings(_env_file=None)
    token = create_jwt(settings)
    async with _make_client(settings) as client:
        response = await client.post(
            "/DevOps",
            headers={API_KEY_HEADER: TEST_API_KEY, JWT_HEADER: token},
            json=VALID_PAYLOAD,
        )

    assert response.status_code == 200
    assert JWT_HEADER not in response.headers


@pytest.mark.integration
async def test_post_devops_rejects_replayed_jwt(base_env: dict[str, str]) -> None:
    settings = Settings(_env_file=None)
    token = create_jwt(settings)
    async with _make_client(settings) as client:
        first = await client.post(
            "/DevOps",
            headers={API_KEY_HEADER: TEST_API_KEY, JWT_HEADER: token},
            json=VALID_PAYLOAD,
        )
        second = await client.post(
            "/DevOps",
            headers={API_KEY_HEADER: TEST_API_KEY, JWT_HEADER: token},
            json=VALID_PAYLOAD,
        )

    assert first.status_code == 200
    assert second.status_code == 409
    assert second.text == "ERROR"


@pytest.mark.integration
async def test_post_devops_allows_only_one_concurrent_request_per_jwt(
    base_env: dict[str, str],
) -> None:
    settings = Settings(_env_file=None)
    token = create_jwt(settings)
    async with _make_client(settings) as client:
        responses = await asyncio.gather(
            *(
                client.post(
                    "/DevOps",
                    headers={API_KEY_HEADER: TEST_API_KEY, JWT_HEADER: token},
                    json=VALID_PAYLOAD,
                )
                for _ in range(10)
            )
        )

    statuses = [resp.status_code for resp in responses]
    assert statuses.count(200) == 1
    assert statuses.count(409) == 9


@pytest.mark.integration
@pytest.mark.parametrize("method", ["GET", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"])
async def test_non_post_methods_return_error(base_env: dict[str, str], method: str) -> None:
    settings = Settings(_env_file=None)
    async with _make_client(settings) as client:
        response = await client.request(method, "/DevOps")

    assert response.status_code == 405
    if method != "HEAD":
        assert response.text == "ERROR"


@pytest.mark.integration
@pytest.mark.parametrize(
    "path",
    ["/", "/health", "/docs", "/redoc", "/openapi.json", "/DevOps/", "/unknown"],
)
async def test_only_devops_endpoint_is_exposed(base_env: dict[str, str], path: str) -> None:
    settings = Settings(_env_file=None)
    async with _make_client(settings) as client:
        response = await client.post(path, json=VALID_PAYLOAD)

    assert response.status_code == 404
    assert response.text == "ERROR"


@pytest.mark.integration
async def test_post_devops_rejects_missing_or_invalid_api_key(
    base_env: dict[str, str],
) -> None:
    settings = Settings(_env_file=None)
    token = create_jwt(settings)
    async with _make_client(settings) as client:
        resp_missing = await client.post(
            "/DevOps", headers={JWT_HEADER: token}, json=VALID_PAYLOAD
        )
        resp_invalid = await client.post(
            "/DevOps",
            headers={API_KEY_HEADER: "invalid-key", JWT_HEADER: token},
            json=VALID_PAYLOAD,
        )

    assert resp_missing.status_code == 401
    assert resp_missing.text == "ERROR"
    assert resp_invalid.status_code == 401
    assert resp_invalid.text == "ERROR"


@pytest.mark.integration
async def test_post_devops_rejects_invalid_jwt(base_env: dict[str, str]) -> None:
    settings = Settings(_env_file=None)
    async with _make_client(settings) as client:
        response = await client.post(
            "/DevOps",
            headers={API_KEY_HEADER: TEST_API_KEY, JWT_HEADER: "not-a-jwt"},
            json=VALID_PAYLOAD,
        )

    assert response.status_code == 401
    assert response.text == "ERROR"


@pytest.mark.integration
async def test_post_devops_rejects_invalid_json_body(base_env: dict[str, str]) -> None:
    settings = Settings(_env_file=None)
    token = create_jwt(settings)
    async with _make_client(settings) as client:
        resp_bad_json = await client.post(
            "/DevOps",
            headers={
                API_KEY_HEADER: TEST_API_KEY,
                JWT_HEADER: token,
                "Content-Type": "application/json",
            },
            content=b"{not-json",
        )
        resp_bad_schema = await client.post(
            "/DevOps",
            headers={API_KEY_HEADER: TEST_API_KEY, JWT_HEADER: token},
            json={"message": "Missing fields"},
        )

    assert resp_bad_json.status_code == 400
    assert resp_bad_json.text == "ERROR"
    assert resp_bad_schema.status_code == 400
    assert resp_bad_schema.text == "ERROR"


@pytest.mark.integration
async def test_post_devops_enforces_origin_verify_header_when_configured(
    base_env: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ORIGIN_VERIFY_HEADER", "X-Origin-Verify")
    monkeypatch.setenv("ORIGIN_VERIFY_SECRET", "top-secret-origin-token")
    settings = Settings(_env_file=None)
    token = create_jwt(settings)
    async with _make_client(settings) as client:
        blocked = await client.post(
            "/DevOps",
            headers={API_KEY_HEADER: TEST_API_KEY, JWT_HEADER: token},
            json=VALID_PAYLOAD,
        )
        allowed = await client.post(
            "/DevOps",
            headers={
                API_KEY_HEADER: TEST_API_KEY,
                JWT_HEADER: token,
                "X-Origin-Verify": "top-secret-origin-token",
            },
            json=VALID_PAYLOAD,
        )

    assert blocked.status_code == 403
    assert blocked.text == "ERROR"
    assert allowed.status_code == 200
