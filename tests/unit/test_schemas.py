"""Unit tests for request/response Pydantic schemas (TDD Red phase)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from devops_service.schemas import DevOpsRequest, DevOpsResponse


@pytest.mark.unit
def test_valid_devops_request_matches_contract() -> None:
    payload = {
        "message": "This is a test",
        "to": "Juan Perez",
        "from": "Rita Asturia",
        "timeToLifeSec": 45,
    }
    req = DevOpsRequest.model_validate(payload)
    assert req.message == "This is a test"
    assert req.to == "Juan Perez"
    assert req.sender == "Rita Asturia"
    assert req.time_to_life_sec == 45


@pytest.mark.unit
@pytest.mark.parametrize(
    "bad_payload",
    [
        {"to": "Juan Perez", "from": "Rita Asturia", "timeToLifeSec": 45},
        {"message": "Hi", "from": "Rita Asturia", "timeToLifeSec": 45},
        {"message": "Hi", "to": "Juan Perez", "timeToLifeSec": 45},
        {"message": "Hi", "to": "Juan Perez", "from": "Rita Asturia"},
        {"message": "", "to": "Juan Perez", "from": "Rita Asturia", "timeToLifeSec": 45},
        {"message": "Hi", "to": "   ", "from": "Rita Asturia", "timeToLifeSec": 45},
        {"message": "Hi", "to": "Juan", "from": "", "timeToLifeSec": 45},
        {"message": "Hi", "to": "Juan", "from": "Rita", "timeToLifeSec": 0},
        {"message": "Hi", "to": "Juan", "from": "Rita", "timeToLifeSec": -5},
        {"message": "Hi", "to": "Juan", "from": "Rita", "timeToLifeSec": "45"},
        {
            "message": "Hi",
            "to": "Juan",
            "from": "Rita",
            "timeToLifeSec": 45,
            "unexpected": "value",
        },
        {"message": "Hi", "to": "Juan", "from": "Rita", "timeToLifeSec": True},
    ],
)
def test_invalid_devops_request_rejected(bad_payload: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        DevOpsRequest.model_validate(bad_payload)


@pytest.mark.unit
def test_devops_response_exact_serialization() -> None:
    resp = DevOpsResponse(message="Hello Juan Perez your message will be sent")
    assert resp.model_dump() == {"message": "Hello Juan Perez your message will be sent"}
