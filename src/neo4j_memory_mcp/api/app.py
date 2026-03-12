from __future__ import annotations

from fastapi import FastAPI, Header, HTTPException

from ..models import (
    HealthResponse,
    MemoryEntryResponse,
    MemorySliceRequest,
    QueryRequest,
    QueryResponse,
    SessionConnectRequest,
    SessionConnectionResponse,
    SessionDisconnectResponse,
)
from ..runtime import build_context
from ..mcp_server.server import create_mcp_server
from ..session_manager import SessionNotConfiguredError

context = build_context()
mcp_server = create_mcp_server(context)
mcp_http_app = mcp_server.http_app(path="/mcp")

app = FastAPI(
    title="Neo4j Memory MCP",
    version="0.1.0",
    lifespan=mcp_http_app.lifespan,
)
app.mount("/mcp-server", mcp_http_app)
app.add_event_handler("shutdown", context.session_manager.close_all)


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        configured_sessions=context.session_manager.configured_count(),
    )


@app.post("/api/session/connect", response_model=SessionConnectionResponse)
def connect_session(
    request: SessionConnectRequest,
) -> SessionConnectionResponse:
    session_token, config = context.session_manager.create(
        uri=request.uri,
        username=request.username,
        password=request.password,
        database=request.database or context.settings.neo4j_default_database,
        read_only=(
            request.read_only
            if request.read_only is not None
            else context.settings.neo4j_default_read_only
        ),
        fetch_size=(
            request.fetch_size
            if request.fetch_size is not None
            else context.settings.neo4j_fetch_size
        ),
        query_timeout_seconds=(
            request.query_timeout_seconds
            if request.query_timeout_seconds is not None
            else context.settings.neo4j_query_timeout_seconds
        ),
    )
    return _session_connection_response(session_token, config)


@app.get("/api/session/status", response_model=SessionConnectionResponse)
def session_status(
    session_token: str = Header(..., alias="X-Session-Token"),
) -> SessionConnectionResponse:
    try:
        config = context.session_manager.get_config(session_token)
    except SessionNotConfiguredError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _session_connection_response(session_token, config)


@app.post("/api/session/disconnect", response_model=SessionDisconnectResponse)
def disconnect_session(
    session_token: str = Header(..., alias="X-Session-Token"),
) -> SessionDisconnectResponse:
    disconnected = context.session_manager.disconnect(session_token)
    return SessionDisconnectResponse(session_token=session_token, disconnected=disconnected)


@app.get("/api/schema", response_model=QueryResponse)
def get_schema(session_token: str = Header(..., alias="X-Session-Token")) -> QueryResponse:
    try:
        neo4j = context.session_manager.get_service(session_token)
    except SessionNotConfiguredError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    stored = context.mirrored_call(session_token, "get_schema", neo4j.get_schema)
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
    session_token: str = Header(..., alias="X-Session-Token"),
) -> QueryResponse:
    try:
        neo4j = context.session_manager.get_service(session_token)
    except SessionNotConfiguredError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    stored = context.mirrored_call(
        session_token,
        "read_cypher",
        neo4j.read_cypher,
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
    session_token: str = Header(..., alias="X-Session-Token"),
) -> QueryResponse:
    try:
        neo4j = context.session_manager.get_service(session_token)
        config = context.session_manager.get_config(session_token)
    except SessionNotConfiguredError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if config.read_only:
        raise HTTPException(status_code=403, detail="Write mode is disabled for this session.")
    stored = context.mirrored_call(
        session_token,
        "write_cypher",
        neo4j.write_cypher,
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
    session_token: str = Header(..., alias="X-Session-Token"),
) -> MemoryEntryResponse:
    return MemoryEntryResponse(memory_path=memory_path, value=context.memory_store.get(session_token, memory_path))


@app.post("/api/memory/slice", response_model=dict)
def slice_memory(
    request: MemorySliceRequest,
    session_token: str = Header(..., alias="X-Session-Token"),
) -> dict:
    return context.memory_store.slice(
        session_token,
        request.memory_path,
        offset=request.offset,
        limit=request.limit,
    )


def _session_connection_response(session_token: str, config: object) -> SessionConnectionResponse:
    return SessionConnectionResponse(
        session_token=session_token,
        connected=True,
        uri=config.uri,
        username=config.username,
        database=config.database,
        read_only=config.read_only,
        fetch_size=config.fetch_size,
        query_timeout_seconds=config.query_timeout_seconds,
    )
