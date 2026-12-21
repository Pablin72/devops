"""Token replay protection stores for single-use JWT enforcement."""

from __future__ import annotations

import asyncio
import hashlib
import time
from collections.abc import Callable
from typing import Any, Protocol

from azure.core.exceptions import ResourceExistsError
from azure.data.tables import TableClient, TableServiceClient
from azure.identity import DefaultAzureCredential

from devops_service.config import ReplayStoreBackend, Settings


class TokenReplayStore(Protocol):
    """Atomic store preventing reuse of JWT IDs (jti) across requests/replicas."""

    async def claim_jti(self, jti: str, expires_at: int) -> bool:
        """Atomically claim a jti until expires_at. Returns False if already claimed."""
        ...  # pragma: no cover


class InMemoryTokenReplayStore:
    """In-process replay store ideal for unit tests and single-node portable Docker runs."""

    def __init__(self, clock: Callable[[], int] | None = None) -> None:
        self._clock = clock or (lambda: int(time.time()))
        self._entries: dict[str, int] = {}
        self._lock = asyncio.Lock()

    async def claim_jti(self, jti: str, expires_at: int) -> bool:
        async with self._lock:
            now = self._clock()
            expired_keys = [key for key, exp in self._entries.items() if exp < now]
            for key in expired_keys:
                del self._entries[key]

            if jti in self._entries:
                return False

            self._entries[jti] = expires_at
            return True


class AzureTableTokenReplayStore:
    """Distributed replay store backed by Azure Table Storage atomic inserts."""

    def __init__(
        self,
        table_client: TableClient | Any,
        clock: Callable[[], int] | None = None,
    ) -> None:
        self._table_client = table_client
        self._clock = clock or (lambda: int(time.time()))

    @staticmethod
    def partition_key_for(jti: str) -> str:
        """Shard keys across 256 deterministic partitions to prevent hot partitions."""
        return hashlib.sha256(jti.encode("utf-8")).hexdigest()[:2]

    def _create_entity_sync(self, jti: str, expires_at: int) -> bool:
        entity = {
            "PartitionKey": self.partition_key_for(jti),
            "RowKey": jti,
            "ExpiresAt": expires_at,
            "ClaimedAt": self._clock(),
        }
        try:
            self._table_client.create_entity(entity=entity)
        except ResourceExistsError:
            return False
        return True

    async def claim_jti(self, jti: str, expires_at: int) -> bool:
        return await asyncio.to_thread(self._create_entity_sync, jti, expires_at)


def build_token_store(settings: Settings) -> TokenReplayStore:
    """Instantiate the configured token replay store backend."""
    if settings.token_store_backend is ReplayStoreBackend.MEMORY:
        return InMemoryTokenReplayStore()

    if settings.azure_table_connection_string.strip():
        service_client = TableServiceClient.from_connection_string(
            settings.azure_table_connection_string
        )
    else:
        credential = DefaultAzureCredential()
        service_client = TableServiceClient(
            endpoint=settings.azure_table_account_url,
            credential=credential,
        )

    service_client.create_table_if_not_exists(settings.azure_table_name)
    table_client = service_client.get_table_client(settings.azure_table_name)
    return AzureTableTokenReplayStore(table_client=table_client)
