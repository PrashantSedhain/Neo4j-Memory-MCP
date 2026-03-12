from typing import Any

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    query: str
    parameters: dict[str, Any] = Field(default_factory=dict)


class SessionConnectRequest(BaseModel):
    uri: str
    username: str
    password: str
    database: str | None = None
    read_only: bool | None = None
    fetch_size: int | None = None
    query_timeout_seconds: int | None = None


class SessionConnectionResponse(BaseModel):
    session_token: str
    connected: bool
    uri: str
    username: str
    database: str
    read_only: bool
    fetch_size: int
    query_timeout_seconds: int


class SessionDisconnectResponse(BaseModel):
    session_token: str
    disconnected: bool


class QueryResponse(BaseModel):
    mode: str
    stored: bool
    memory_path: str | None = None
    result: Any = None
    preview: str


class MemorySliceRequest(BaseModel):
    memory_path: str
    offset: int = 0
    limit: int = 50


class MemoryEntryResponse(BaseModel):
    memory_path: str
    value: Any


class HealthResponse(BaseModel):
    status: str
    configured_sessions: int
