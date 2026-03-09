from __future__ import annotations

import json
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


class MemoryStore:
    def __init__(self, root_dir: Path, inline_limit_bytes: int = 4096) -> None:
        self.root_dir = root_dir
        self.inline_limit_bytes = inline_limit_bytes
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def is_memory_path(self, value: str) -> bool:
        if "/" in value:
            base = value.split("/", 1)[0]
            return self._entry_path(base).exists()
        return self._entry_path(value).exists()

    def resolve_if_pointer(self, value: Any) -> Any:
        if isinstance(value, str) and self.is_memory_path(value):
            return self.get(value)
        if isinstance(value, dict):
            return {key: self.resolve_if_pointer(item) for key, item in value.items()}
        if isinstance(value, list):
            return [self.resolve_if_pointer(item) for item in value]
        return value

    def store(self, tool_name: str, value: Any, always_store: bool = True) -> StoredValue:
        preview = self._preview(value)
        should_store = always_store or self._serialized_size(value) > self.inline_limit_bytes
        if not should_store:
            return StoredValue(memory_path="", stored=False, value=value, preview=preview)

        base_path = f"{tool_name}-{uuid.uuid4()}"
        self._entry_path(base_path).write_text(
            json.dumps(value, ensure_ascii=True, indent=2, default=str),
            encoding="utf-8",
        )
        return StoredValue(memory_path=base_path, stored=True, value=value, preview=preview)

    def get(self, memory_path: str) -> Any:
        base_path, *parts = memory_path.split("/")
        value = json.loads(self._entry_path(base_path).read_text(encoding="utf-8"))
        for part in parts:
            if isinstance(value, dict):
                value = value[part]
            elif isinstance(value, list):
                value = value[int(part)]
            else:
                raise KeyError(f"Cannot descend into non-container value at '{part}'.")
        return value

    def describe(self, memory_path: str) -> dict[str, Any]:
        value = self.get(memory_path)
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

    def slice(self, memory_path: str, offset: int = 0, limit: int = 50) -> dict[str, Any]:
        value = self.get(memory_path)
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

    def _entry_path(self, base_path: str) -> Path:
        return self.root_dir / f"{base_path}.json"

    @staticmethod
    def _preview(value: Any) -> str:
        rendered = json.dumps(value, ensure_ascii=True, default=str)
        return rendered[:240] + ("..." if len(rendered) > 240 else "")

    @staticmethod
    def _serialized_size(value: Any) -> int:
        return len(json.dumps(value, ensure_ascii=True, default=str).encode("utf-8"))
