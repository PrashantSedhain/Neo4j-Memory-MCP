from typing import Any

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    query: str
    parameters: dict[str, Any] = Field(default_factory=dict)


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
    database: str
    read_only: bool
