from __future__ import annotations

from fastapi import FastAPI, Header, HTTPException

from ..models import HealthResponse, MemoryEntryResponse, MemorySliceRequest, QueryRequest, QueryResponse
from ..runtime import build_context
from ..mcp_server.server import create_mcp_server

context = build_context()
mcp_server = create_mcp_server(context)
mcp_http_app = mcp_server.http_app(path="/mcp")

app = FastAPI(
    title="Neo4j Memory MCP",
    version="0.1.0",
    lifespan=mcp_http_app.lifespan,
)
app.mount("/mcp-server", mcp_http_app)
app.add_event_handler("shutdown", context.neo4j.close)


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        database=context.settings.neo4j_database,
        read_only=context.settings.neo4j_read_only,
    )


@app.get("/api/schema", response_model=QueryResponse)
def get_schema(session_id: str = Header(..., alias="X-Session-Id")) -> QueryResponse:
    stored = context.mirrored_call(session_id, "get_schema", context.neo4j.get_schema)
    if stored.stored:
        return QueryResponse(
            mode="memory-pointer",
            stored=True,
            memory_path=stored.memory_path,
            preview=stored.preview,
        )
    return QueryResponse(mode="inline", stored=False, result=stored.value, preview=stored.preview)


@app.post("/api/query/read", response_model=QueryResponse)
def read_query(
    request: QueryRequest,
    session_id: str = Header(..., alias="X-Session-Id"),
) -> QueryResponse:
    stored = context.mirrored_call(
        session_id,
        "read_cypher",
        context.neo4j.read_cypher,
        query=request.query,
        parameters=request.parameters,
    )
    if stored.stored:
        return QueryResponse(
            mode="memory-pointer",
            stored=True,
            memory_path=stored.memory_path,
            preview=stored.preview,
        )
    return QueryResponse(mode="inline", stored=False, result=stored.value, preview=stored.preview)


@app.post("/api/query/write", response_model=QueryResponse)
def write_query(
    request: QueryRequest,
    session_id: str = Header(..., alias="X-Session-Id"),
) -> QueryResponse:
    if context.settings.neo4j_read_only:
        raise HTTPException(status_code=403, detail="Write mode is disabled.")
    stored = context.mirrored_call(
        session_id,
        "write_cypher",
        context.neo4j.write_cypher,
        query=request.query,
        parameters=request.parameters,
    )
    if stored.stored:
        return QueryResponse(
            mode="memory-pointer",
            stored=True,
            memory_path=stored.memory_path,
            preview=stored.preview,
        )
    return QueryResponse(mode="inline", stored=False, result=stored.value, preview=stored.preview)


@app.get("/api/memory/{memory_path:path}", response_model=MemoryEntryResponse)
def get_memory(
    memory_path: str,
    session_id: str = Header(..., alias="X-Session-Id"),
) -> MemoryEntryResponse:
    return MemoryEntryResponse(memory_path=memory_path, value=context.memory_store.get(session_id, memory_path))


@app.post("/api/memory/slice", response_model=dict)
def slice_memory(
    request: MemorySliceRequest,
    session_id: str = Header(..., alias="X-Session-Id"),
) -> dict:
    return context.memory_store.slice(
        session_id,
        request.memory_path,
        offset=request.offset,
        limit=request.limit,
    )
