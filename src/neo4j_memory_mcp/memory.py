from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class StoredValue:
    memory_path: str
    stored: bool
    value: Any
    preview: str


SESSION_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
MEMORY_NAME_SANITIZE_PATTERN = re.compile(r"[^A-Za-z0-9._-]+")
MAX_MEMORY_NAME_LENGTH = 48


class MemoryStore:
    def __init__(self, root_dir: Path, inline_limit_bytes: int = 4096) -> None:
        self.root_dir = root_dir
        self.inline_limit_bytes = inline_limit_bytes
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def is_memory_path(self, session_id: str, value: str) -> bool:
        if "/" in value:
            base = value.split("/", 1)[0]
            return self._entry_path(session_id, base).exists()
        return self._entry_path(session_id, value).exists()

    def resolve_if_pointer(self, session_id: str, value: Any) -> Any:
        if isinstance(value, str) and self.is_memory_path(session_id, value):
            return self.get(session_id, value)
        if isinstance(value, dict):
            return {key: self.resolve_if_pointer(session_id, item) for key, item in value.items()}
        if isinstance(value, list):
            return [self.resolve_if_pointer(session_id, item) for item in value]
        return value

    def store(self, session_id: str, tool_name: str, value: Any, always_store: bool = True) -> StoredValue:
        normalized_session_id = self._normalize_session_id(session_id)
        preview = self._preview(value)
        should_store = always_store or self._serialized_size(value) > self.inline_limit_bytes
        if not should_store:
            return StoredValue(memory_path="", stored=False, value=value, preview=preview)

        safe_tool_name = self._normalize_memory_name(tool_name)
        base_path = f"{safe_tool_name}-{uuid.uuid4()}"
        self._entry_path(normalized_session_id, base_path, create_session_dir=True).write_text(
            json.dumps(value, ensure_ascii=True, indent=2, default=str),
            encoding="utf-8",
        )
        return StoredValue(memory_path=base_path, stored=True, value=value, preview=preview)

    def get(self, session_id: str, memory_path: str) -> Any:
        normalized_session_id = self._normalize_session_id(session_id)
        base_path, parts = self._split_memory_path(memory_path)
        value = json.loads(self._entry_path(normalized_session_id, base_path).read_text(encoding="utf-8"))
        for part in parts:
            if isinstance(value, dict):
                value = value[part]
            elif isinstance(value, list):
                value = value[int(part)]
            else:
                raise KeyError(f"Cannot descend into non-container value at '{part}'.")
        return value

    def describe(self, session_id: str, memory_path: str) -> dict[str, Any]:
        value = self.get(session_id, memory_path)
        description = {
            "memory_path": memory_path,
            "type": type(value).__name__,
            "preview": self._preview(value),
        }
        if isinstance(value, dict):
            description["keys"] = sorted(value.keys())
        elif isinstance(value, list):
            description["length"] = len(value)
        return description

    def slice(self, session_id: str, memory_path: str, offset: int = 0, limit: int = 50) -> dict[str, Any]:
        value = self.get(session_id, memory_path)
        if not isinstance(value, list):
            raise TypeError("Slice access is only supported for list values.")
        end = offset + limit
        return {
            "memory_path": memory_path,
            "offset": offset,
            "limit": limit,
            "total": len(value),
            "items": value[offset:end],
        }

    def _entry_path(self, session_id: str, base_path: str, *, create_session_dir: bool = False) -> Path:
        session_dir = self.root_dir / self._normalize_session_id(session_id)
        if create_session_dir:
            session_dir.mkdir(parents=True, exist_ok=True)
        return session_dir / f"{base_path}.json"

    @staticmethod
    def _split_memory_path(memory_path: str) -> tuple[str, list[str]]:
        base_path, *parts = memory_path.split("/")
        return base_path, parts

    @staticmethod
    def _normalize_session_id(session_id: str) -> str:
        if not SESSION_ID_PATTERN.fullmatch(session_id):
            raise ValueError(
                "Session ID must be 1-128 characters using only letters, numbers, dot, underscore, or hyphen."
            )
        return session_id

    @staticmethod
    def _normalize_memory_name(name: str) -> str:
        normalized = MEMORY_NAME_SANITIZE_PATTERN.sub("-", name.strip()).strip("-.")
        if not normalized:
            return "memory"
        return normalized[:MAX_MEMORY_NAME_LENGTH]

    @staticmethod
    def _preview(value: Any) -> str:
        rendered = json.dumps(value, ensure_ascii=True, default=str)
        return rendered[:240] + ("..." if len(rendered) > 240 else "")

    @staticmethod
    def _serialized_size(value: Any) -> int:
        return len(json.dumps(value, ensure_ascii=True, default=str).encode("utf-8"))
