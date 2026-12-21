"""Pydantic schemas defining the exact /DevOps request and response contracts."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator


class DevOpsRequest(BaseModel):
    """Inbound JSON payload contract for POST /DevOps."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True, str_strip_whitespace=True)

    message: str = Field(min_length=1)
    to: str = Field(min_length=1)
    sender: str = Field(alias="from", min_length=1)
    time_to_life_sec: StrictInt = Field(alias="timeToLifeSec", gt=0)

    @field_validator("message", "to", "sender")
    @classmethod
    def reject_blank_strings(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Field must not be blank.")
        return value


class DevOpsResponse(BaseModel):
    """Outbound JSON payload contract for POST /DevOps."""

    model_config = ConfigDict(extra="forbid")

    message: str
