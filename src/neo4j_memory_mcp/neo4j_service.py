from __future__ import annotations

import re
from typing import Any

from neo4j import GraphDatabase


READ_ONLY_BLOCKLIST = re.compile(
    r"\b("
    r"create|merge|delete|detach|set|remove|drop|alter|rename|"
    r"call\s+dbms|call\s+apoc\.|load\s+csv|start\s+database|stop\s+database|"
    r"show\s+users|show\s+roles|show\s+databases|profile"
    r")\b",
    re.IGNORECASE,
)


class Neo4jService:
    def __init__(
        self,
        *,
        uri: str,
        username: str,
        password: str,
        database: str,
        fetch_size: int,
        query_timeout_seconds: int,
    ) -> None:
        self.database = database
        self.fetch_size = fetch_size
        self.query_timeout_seconds = query_timeout_seconds
        self.driver = GraphDatabase.driver(uri, auth=(username, password))

    def close(self) -> None:
        self.driver.close()

    def get_schema(self) -> dict[str, Any]:
        query = """
        CALL apoc.meta.schema()
        YIELD value
        RETURN value AS schema
        """
        records = self._run(query, {})
        return records[0]["schema"] if records else {}

    def read_cypher(self, query: str, parameters: dict[str, Any]) -> list[dict[str, Any]]:
        if READ_ONLY_BLOCKLIST.search(query):
            raise ValueError("Query rejected by read-only guard.")
        return self._run(query, parameters)

    def write_cypher(self, query: str, parameters: dict[str, Any]) -> dict[str, Any]:
        with self.driver.session(database=self.database) as session:
            result = session.run(
                query,
                parameters=parameters,
                timeout=self.query_timeout_seconds,
            )
            summary = result.consume()
        counters = summary.counters
        return {
            "nodes_created": counters.nodes_created,
            "nodes_deleted": counters.nodes_deleted,
            "relationships_created": counters.relationships_created,
            "relationships_deleted": counters.relationships_deleted,
            "properties_set": counters.properties_set,
            "labels_added": counters.labels_added,
            "labels_removed": counters.labels_removed,
            "indexes_added": counters.indexes_added,
            "indexes_removed": counters.indexes_removed,
            "constraints_added": counters.constraints_added,
            "constraints_removed": counters.constraints_removed,
            "contains_updates": counters.contains_updates,
        }

    def _run(self, query: str, parameters: dict[str, Any]) -> list[dict[str, Any]]:
        with self.driver.session(database=self.database, fetch_size=self.fetch_size) as session:
            result = session.run(
                query,
                parameters=parameters,
                timeout=self.query_timeout_seconds,
            )
            return [record.data() for record in result]
