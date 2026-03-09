from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    neo4j_uri: str = Field(..., alias="NEO4J_URI")
    neo4j_username: str = Field(..., alias="NEO4J_USERNAME")
    neo4j_password: str = Field(..., alias="NEO4J_PASSWORD")
    neo4j_database: str = Field("neo4j", alias="NEO4J_DATABASE")
    neo4j_read_only: bool = Field(True, alias="NEO4J_READ_ONLY")
    neo4j_fetch_size: int = Field(1000, alias="NEO4J_FETCH_SIZE")
    neo4j_query_timeout_seconds: int = Field(30, alias="NEO4J_QUERY_TIMEOUT_SECONDS")
    neo4j_memory_dir: Path = Field(Path(".runtime-memory"), alias="NEO4J_MEMORY_DIR")
    neo4j_memory_always_store: bool = Field(True, alias="NEO4J_MEMORY_ALWAYS_STORE")
    neo4j_memory_inline_limit_bytes: int = Field(4096, alias="NEO4J_MEMORY_INLINE_LIMIT_BYTES")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        populate_by_name=True,
        extra="ignore",
    )
