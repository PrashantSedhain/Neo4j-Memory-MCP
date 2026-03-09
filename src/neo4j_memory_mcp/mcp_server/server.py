from __future__ import annotations

from typing import Any

from fastmcp import FastMCP

from ..models import QueryResponse
from ..runtime import AppContext


def create_mcp_server(context: AppContext) -> FastMCP:
    mcp = FastMCP("neo4j-memory-mcp")

    @mcp.tool(name="get-schema")
    def get_schema() -> dict[str, Any]:
        stored = context.mirrored_call("get_schema", context.neo4j.get_schema)
        return _tool_result(stored).model_dump()

    @mcp.tool(name="read-cypher")
    def read_cypher(query: str, parameters: dict[str, Any] | None = None) -> dict[str, Any]:
        stored = context.mirrored_call(
            "read_cypher",
            context.neo4j.read_cypher,
            query=query,
            parameters=parameters or {},
        )
        return _tool_result(stored).model_dump()

    if not context.settings.neo4j_read_only:
        @mcp.tool(name="write-cypher")
        def write_cypher(query: str, parameters: dict[str, Any] | None = None) -> dict[str, Any]:
            stored = context.mirrored_call(
                "write_cypher",
                context.neo4j.write_cypher,
                query=query,
                parameters=parameters or {},
            )
            return _tool_result(stored).model_dump()

    @mcp.tool(name="describe-memory")
    def describe_memory(memory_path: str) -> dict[str, Any]:
        return context.memory_store.describe(memory_path)

    @mcp.tool(name="retrieve-final-answer-from-memory")
    def retrieve_final_answer_from_memory(memory_path: str) -> Any:
        return context.memory_store.get(memory_path)

    @mcp.tool(name="slice-memory-list")
    def slice_memory_list(memory_path: str, offset: int = 0, limit: int = 50) -> dict[str, Any]:
        return context.memory_store.slice(memory_path, offset=offset, limit=limit)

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
