"""Unit tests for structured JSON logging formatter."""

from __future__ import annotations

import json
import logging

import pytest

from devops_service.logging_config import JsonFormatter, configure_logging


@pytest.mark.unit
def test_json_formatter_outputs_expected_fields() -> None:
    formatter = JsonFormatter()
    record = logging.LogRecord(
        name="devops_service",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="http_request",
        args=(),
        exc_info=None,
    )
    record.request_id = "req-123"
    record.method = "POST"
    record.path = "/DevOps"
    record.status_code = 200
    record.duration_ms = 1.25

    parsed = json.loads(formatter.format(record))
    assert parsed["level"] == "INFO"
    assert parsed["message"] == "http_request"
    assert parsed["request_id"] == "req-123"
    assert parsed["method"] == "POST"
    assert parsed["path"] == "/DevOps"
    assert parsed["status_code"] == 200
    assert parsed["duration_ms"] == 1.25
    assert "timestamp" in parsed


@pytest.mark.unit
def test_configure_logging_sets_level_and_json_handler() -> None:
    configure_logging("info")
    root = logging.getLogger()
    assert root.level == logging.INFO
    assert len(root.handlers) == 1
    assert isinstance(root.handlers[0].formatter, JsonFormatter)
