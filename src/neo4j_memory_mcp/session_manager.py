from __future__ import annotations

import re
import secrets
from dataclasses import dataclass
from threading import Lock

from .neo4j_service import Neo4jService


SESSION_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,128}$")


@dataclass(slots=True)
class SessionNeo4jConfig:
    uri: str
    username: str
    database: str
    read_only: bool
    fetch_size: int
    query_timeout_seconds: int


@dataclass(slots=True)
class SessionEntry:
    config: SessionNeo4jConfig
    service: Neo4jService


class SessionNotConfiguredError(KeyError):
    pass


class SessionManager:
    def __init__(self) -> None:
        self._sessions: dict[str, SessionEntry] = {}
        self._lock = Lock()

    def create(
        self,
        *,
        uri: str,
        username: str,
        password: str,
        database: str,
        read_only: bool,
        fetch_size: int,
        query_timeout_seconds: int,
    ) -> tuple[str, SessionNeo4jConfig]:
        session_token = self._new_session_token()
        config = self.configure(
            session_token,
            uri=uri,
            username=username,
            password=password,
            database=database,
            read_only=read_only,
            fetch_size=fetch_size,
            query_timeout_seconds=query_timeout_seconds,
        )
        return session_token, config

    def configure(
        self,
        session_token: str,
        *,
        uri: str,
        username: str,
        password: str,
        database: str,
        read_only: bool,
        fetch_size: int,
        query_timeout_seconds: int,
    ) -> SessionNeo4jConfig:
        normalized_session_id = self._normalize_session_id(session_token)
        service = Neo4jService(
            uri=uri,
            username=username,
            password=password,
            database=database,
            fetch_size=fetch_size,
            query_timeout_seconds=query_timeout_seconds,
        )
        config = SessionNeo4jConfig(
            uri=uri,
            username=username,
            database=database,
            read_only=read_only,
            fetch_size=fetch_size,
            query_timeout_seconds=query_timeout_seconds,
        )
        with self._lock:
            previous = self._sessions.get(normalized_session_id)
            self._sessions[normalized_session_id] = SessionEntry(config=config, service=service)
        if previous is not None:
            previous.service.close()
        return config

    def get_service(self, session_token: str) -> Neo4jService:
        normalized_session_id = self._normalize_session_id(session_token)
        with self._lock:
            entry = self._sessions.get(normalized_session_id)
        if entry is None:
            raise SessionNotConfiguredError(
                f"Session token '{normalized_session_id}' has no configured Neo4j connection."
            )
        return entry.service

    def get_config(self, session_token: str) -> SessionNeo4jConfig:
        normalized_session_id = self._normalize_session_id(session_token)
        with self._lock:
            entry = self._sessions.get(normalized_session_id)
        if entry is None:
            raise SessionNotConfiguredError(
                f"Session token '{normalized_session_id}' has no configured Neo4j connection."
            )
        return entry.config

    def disconnect(self, session_token: str) -> bool:
        normalized_session_id = self._normalize_session_id(session_token)
        with self._lock:
            entry = self._sessions.pop(normalized_session_id, None)
        if entry is None:
            return False
        entry.service.close()
        return True

    def is_configured(self, session_token: str) -> bool:
        normalized_session_id = self._normalize_session_id(session_token)
        with self._lock:
            return normalized_session_id in self._sessions

    def configured_count(self) -> int:
        with self._lock:
            return len(self._sessions)

    def close_all(self) -> None:
        with self._lock:
            entries = list(self._sessions.values())
            self._sessions.clear()
        for entry in entries:
            entry.service.close()

    def _new_session_token(self) -> str:
        while True:
            candidate = secrets.token_urlsafe(24)
            normalized = self._normalize_session_id(candidate)
            with self._lock:
                if normalized not in self._sessions:
                    return normalized

    @staticmethod
    def _normalize_session_id(session_token: str) -> str:
        if not SESSION_ID_PATTERN.fullmatch(session_token):
            raise ValueError(
                "Session token must be 1-128 characters using only letters, numbers, dot, underscore, or hyphen."
            )
        return session_token
