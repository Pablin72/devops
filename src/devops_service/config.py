"""Application configuration loaded from environment variables."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ReplayStoreBackend(StrEnum):
    """Supported JWT replay protection storage backends."""

    MEMORY = "memory"
    AZURE_TABLE = "azure_table"


class Settings(BaseSettings):
    """Typed runtime settings following 12-factor conventions."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    devops_api_key: SecretStr = Field(min_length=1)
    jwt_secret: SecretStr
    jwt_algorithm: Literal["HS256"] = "HS256"
    jwt_issuer: str = "devops-service"
    jwt_audience: str = "devops-clients"
    jwt_ttl_seconds: int = Field(default=300, gt=0, le=3600)
    rotate_jwt_header: bool = True

    token_store_backend: ReplayStoreBackend = ReplayStoreBackend.MEMORY
    azure_table_name: str = "usedjtis"
    azure_table_connection_string: str = ""
    azure_table_account_url: str = ""

    origin_verify_header: str = ""
    origin_verify_secret: SecretStr = Field(default_factory=lambda: SecretStr(""))

    log_level: str = "INFO"

    @field_validator("jwt_secret")
    @classmethod
    def validate_jwt_secret_length(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters long.")
        return value

    @model_validator(mode="after")
    def validate_cross_field_constraints(self) -> Settings:
        if (
            self.token_store_backend is ReplayStoreBackend.AZURE_TABLE
            and not self.azure_table_connection_string.strip()
            and not self.azure_table_account_url.strip()
        ):
            raise ValueError(
                "AZURE_TABLE_CONNECTION_STRING or AZURE_TABLE_ACCOUNT_URL is required "
                "when TOKEN_STORE_BACKEND='azure_table'."
            )

        has_header = bool(self.origin_verify_header.strip())
        has_secret = bool(self.origin_verify_secret.get_secret_value().strip())
        if has_header != has_secret:
            raise ValueError(
                "ORIGIN_VERIFY_HEADER and ORIGIN_VERIFY_SECRET must both be set or both be empty."
            )

        return self
