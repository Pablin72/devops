"""Unit tests for distributed JWT replay stores (TDD Red phase)."""

from __future__ import annotations

import asyncio
from unittest.mock import MagicMock

import pytest
from azure.core.exceptions import ResourceExistsError

from devops_service.config import Settings
from devops_service.token_store import (
    AzureTableTokenReplayStore,
    InMemoryTokenReplayStore,
    build_token_store,
)


@pytest.mark.unit
async def test_in_memory_store_allows_first_use_and_rejects_replay() -> None:
    store = InMemoryTokenReplayStore(clock=lambda: 1000)
    assert await store.claim_jti("jti-1", expires_at=1300) is True
    assert await store.claim_jti("jti-1", expires_at=1300) is False
    assert await store.claim_jti("jti-2", expires_at=1300) is True


@pytest.mark.unit
async def test_in_memory_store_purges_expired_entries() -> None:
    now = {"t": 1000}
    store = InMemoryTokenReplayStore(clock=lambda: now["t"])
    assert await store.claim_jti("jti-exp", expires_at=1050) is True
    now["t"] = 1051
    assert await store.claim_jti("jti-exp", expires_at=1200) is True


@pytest.mark.unit
async def test_in_memory_store_is_safe_under_concurrent_claims() -> None:
    store = InMemoryTokenReplayStore(clock=lambda: 1000)
    results = await asyncio.gather(*(store.claim_jti("same-jti", 1300) for _ in range(20)))
    assert results.count(True) == 1
    assert results.count(False) == 19


@pytest.mark.unit
async def test_azure_table_store_creates_entity_once_and_rejects_conflict() -> None:
    fake_client = MagicMock()
    fake_client.create_entity.side_effect = [None, ResourceExistsError("exists")]
    store = AzureTableTokenReplayStore(table_client=fake_client, clock=lambda: 1000)

    assert await store.claim_jti("jti-azure-1", expires_at=1300) is True
    assert await store.claim_jti("jti-azure-1", expires_at=1300) is False
    assert fake_client.create_entity.call_count == 2
    created_entity = fake_client.create_entity.call_args_list[0].kwargs["entity"]
    assert created_entity["RowKey"] == "jti-azure-1"
    assert created_entity["ExpiresAt"] == 1300


@pytest.mark.unit
def test_azure_table_store_partition_key_is_deterministic_and_bounded() -> None:
    pk_a = AzureTableTokenReplayStore.partition_key_for("abc-123")
    pk_b = AzureTableTokenReplayStore.partition_key_for("abc-123")
    assert pk_a == pk_b
    assert len(pk_a) == 2


@pytest.mark.unit
def test_build_token_store_returns_in_memory_for_memory_backend(base_env: dict[str, str]) -> None:
    settings = Settings(_env_file=None)
    store = build_token_store(settings)
    assert isinstance(store, InMemoryTokenReplayStore)


@pytest.mark.unit
def test_build_token_store_azure_connection_string(
    base_env: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TOKEN_STORE_BACKEND", "azure_table")
    monkeypatch.setenv(
        "AZURE_TABLE_CONNECTION_STRING",
        "DefaultEndpointsProtocol=https;AccountName=testacct;AccountKey=dGVzdA==;EndpointSuffix=core.windows.net",
    )
    settings = Settings(_env_file=None)
    fake_service = MagicMock()
    fake_table = MagicMock()
    fake_service.get_table_client.return_value = fake_table
    monkeypatch.setattr(
        "devops_service.token_store.TableServiceClient.from_connection_string",
        MagicMock(return_value=fake_service),
    )
    store = build_token_store(settings)
    assert isinstance(store, AzureTableTokenReplayStore)
    fake_service.create_table_if_not_exists.assert_called_once_with("usedjtis")


@pytest.mark.unit
def test_build_token_store_azure_managed_identity(
    base_env: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TOKEN_STORE_BACKEND", "azure_table")
    monkeypatch.setenv("AZURE_TABLE_ACCOUNT_URL", "https://testacct.table.core.windows.net")
    settings = Settings(_env_file=None)
    fake_service = MagicMock()
    fake_service.get_table_client.return_value = MagicMock()
    monkeypatch.setattr(
        "devops_service.token_store.DefaultAzureCredential",
        MagicMock(return_value="fake-credential"),
    )
    monkeypatch.setattr(
        "devops_service.token_store.TableServiceClient",
        MagicMock(return_value=fake_service),
    )
    store = build_token_store(settings)
    assert isinstance(store, AzureTableTokenReplayStore)
    fake_service.create_table_if_not_exists.assert_called_once_with("usedjtis")
