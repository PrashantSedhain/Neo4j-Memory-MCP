from __future__ import annotations

from typing import Any

from fastmcp import FastMCP

from ..models import QueryResponse
from ..runtime import AppContext


def create_mcp_server(context: AppContext) -> FastMCP:
    mcp = FastMCP("neo4j-memory-mcp")

    @mcp.tool(name="get-schema")
    def get_schema(session_id: str) -> dict[str, Any]:
        stored = context.mirrored_call(session_id, "get_schema", context.neo4j.get_schema)
        return _tool_result(stored).model_dump()

    @mcp.tool(name="read-cypher")
    def read_cypher(
        session_id: str,
        query: str,
        parameters: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        stored = context.mirrored_call(
            session_id,
            "read_cypher",
            context.neo4j.read_cypher,
            query=query,
            parameters=parameters or {},
        )
        return _tool_result(stored).model_dump()

    if not context.settings.neo4j_read_only:
        @mcp.tool(name="write-cypher")
        def write_cypher(
            session_id: str,
            query: str,
            parameters: dict[str, Any] | None = None,
        ) -> dict[str, Any]:
            stored = context.mirrored_call(
                session_id,
                "write_cypher",
                context.neo4j.write_cypher,
                query=query,
                parameters=parameters or {},
            )
            return _tool_result(stored).model_dump()

    @mcp.tool(name="describe-memory")
    def describe_memory(session_id: str, memory_path: str) -> dict[str, Any]:
        return context.memory_store.describe(session_id, memory_path)

    @mcp.tool(name="retrieve-final-answer-from-memory")
    def retrieve_final_answer_from_memory(session_id: str, memory_path: str) -> Any:
        return context.memory_store.get(session_id, memory_path)

    @mcp.tool(name="slice-memory-list")
    def slice_memory_list(
        session_id: str,
        memory_path: str,
        offset: int = 0,
        limit: int = 50,
    ) -> dict[str, Any]:
        return context.memory_store.slice(session_id, memory_path, offset=offset, limit=limit)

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
