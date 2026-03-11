from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from .config import Settings
from .memory import MemoryStore, StoredValue
from .neo4j_service import Neo4jService


@dataclass(slots=True)
class AppContext:
    settings: Settings
    memory_store: MemoryStore
    neo4j: Neo4jService

    def mirrored_call(
        self,
        session_id: str,
        tool_name: str,
        func: Callable[..., Any],
        **kwargs: Any,
    ) -> StoredValue:
        resolved = {
            key: self.memory_store.resolve_if_pointer(session_id, value)
            for key, value in kwargs.items()
        }
        result = func(**resolved)
        return self.memory_store.store(
            session_id=session_id,
            tool_name=tool_name,
            value=result,
            always_store=self.settings.neo4j_memory_always_store,
        )


def build_context() -> AppContext:
    settings = Settings()
    memory_store = MemoryStore(
        root_dir=settings.neo4j_memory_dir,
        inline_limit_bytes=settings.neo4j_memory_inline_limit_bytes,
    )
    neo4j = Neo4jService(
        uri=settings.neo4j_uri,
        username=settings.neo4j_username,
        password=settings.neo4j_password,
        database=settings.neo4j_database,
        fetch_size=settings.neo4j_fetch_size,
        query_timeout_seconds=settings.neo4j_query_timeout_seconds,
    )
    return AppContext(settings=settings, memory_store=memory_store, neo4j=neo4j)
