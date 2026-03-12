from __future__ import annotations

from typing import Any

from fastmcp import FastMCP

from ..models import QueryResponse
from ..runtime import AppContext
from ..session_manager import SessionNotConfiguredError


def create_mcp_server(context: AppContext) -> FastMCP:
    mcp = FastMCP("neo4j-memory-mcp")

    @mcp.tool(name="configure-neo4j-session")
    def configure_neo4j_session(
        uri: str,
        username: str,
        password: str,
        database: str | None = None,
        read_only: bool | None = None,
        fetch_size: int | None = None,
        query_timeout_seconds: int | None = None,
    ) -> dict[str, Any]:
        session_token, config = context.session_manager.create(
            uri=uri,
            username=username,
            password=password,
            database=database or context.settings.neo4j_default_database,
            read_only=(
                read_only
                if read_only is not None
                else context.settings.neo4j_default_read_only
            ),
            fetch_size=(
                fetch_size
                if fetch_size is not None
                else context.settings.neo4j_fetch_size
            ),
            query_timeout_seconds=(
                query_timeout_seconds
                if query_timeout_seconds is not None
                else context.settings.neo4j_query_timeout_seconds
            ),
        )
        return _session_status(session_token, config)

    @mcp.tool(name="get-neo4j-session-status")
    def get_neo4j_session_status(session_token: str) -> dict[str, Any]:
        try:
            config = context.session_manager.get_config(session_token)
        except SessionNotConfiguredError as exc:
            return {"session_token": session_token, "connected": False, "detail": str(exc)}
        return _session_status(session_token, config)

    @mcp.tool(name="disconnect-neo4j-session")
    def disconnect_neo4j_session(session_token: str) -> dict[str, Any]:
        return {
            "session_token": session_token,
            "disconnected": context.session_manager.disconnect(session_token),
        }

    @mcp.tool(name="get-schema")
    def get_schema(session_token: str) -> dict[str, Any]:
        neo4j = context.session_manager.get_service(session_token)
        stored = context.mirrored_call(session_token, "get_schema", neo4j.get_schema)
        return _tool_result(stored).model_dump()

    @mcp.tool(name="read-cypher")
    def read_cypher(
        session_token: str,
        query: str,
        parameters: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        neo4j = context.session_manager.get_service(session_token)
        stored = context.mirrored_call(
            session_token,
            "read_cypher",
            neo4j.read_cypher,
            query=query,
            parameters=parameters or {},
        )
        return _tool_result(stored).model_dump()

    @mcp.tool(name="write-cypher")
    def write_cypher(
        session_token: str,
        query: str,
        parameters: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        config = context.session_manager.get_config(session_token)
        if config.read_only:
            raise ValueError("Write mode is disabled for this session.")
        neo4j = context.session_manager.get_service(session_token)
        stored = context.mirrored_call(
            session_token,
            "write_cypher",
            neo4j.write_cypher,
            query=query,
            parameters=parameters or {},
        )
        return _tool_result(stored).model_dump()

    @mcp.tool(name="describe-memory")
    def describe_memory(session_token: str, memory_path: str) -> dict[str, Any]:
        return context.memory_store.describe(session_token, memory_path)

    @mcp.tool(name="retrieve-final-answer-from-memory")
    def retrieve_final_answer_from_memory(session_token: str, memory_path: str) -> Any:
        return context.memory_store.get(session_token, memory_path)

    @mcp.tool(name="slice-memory-list")
    def slice_memory_list(
        session_token: str,
        memory_path: str,
        offset: int = 0,
        limit: int = 50,
    ) -> dict[str, Any]:
        return context.memory_store.slice(session_token, memory_path, offset=offset, limit=limit)

    return mcp


def _tool_result(stored: Any) -> QueryResponse:
    preview = stored.preview
    if stored.stored:
        return QueryResponse(
            mode="memory-pointer",
            stored=True,
            memory_path=stored.memory_path,
            preview=(
                f"Stored result at '{stored.memory_path}'. "
                "Use retrieve-final-answer-from-memory for the full payload."
            ),
        )
    return QueryResponse(
        mode="inline",
        stored=False,
        result=stored.value,
        preview=preview,
    )


def _session_status(session_token: str, config: Any) -> dict[str, Any]:
    return {
        "session_token": session_token,
        "connected": True,
        "uri": config.uri,
        "username": config.username,
        "database": config.database,
        "read_only": config.read_only,
        "fetch_size": config.fetch_size,
        "query_timeout_seconds": config.query_timeout_seconds,
    }
