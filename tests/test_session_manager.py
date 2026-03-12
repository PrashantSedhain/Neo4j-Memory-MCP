import unittest
from unittest.mock import patch

from neo4j_memory_mcp.session_manager import SessionManager, SessionNotConfiguredError


class FakeNeo4jService:
    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.closed = False

    def close(self) -> None:
        self.closed = True


class SessionManagerTest(unittest.TestCase):
    @patch("neo4j_memory_mcp.session_manager.Neo4jService", FakeNeo4jService)
    def test_create_and_disconnect_session(self) -> None:
        manager = SessionManager()

        session_token, config = manager.create(
            uri="bolt://localhost:7687",
            username="neo4j",
            password="secret",
            database="neo4j",
            read_only=True,
            fetch_size=1000,
            query_timeout_seconds=30,
        )

        self.assertTrue(session_token)
        self.assertTrue(manager.is_configured(session_token))
        self.assertEqual(config.uri, "bolt://localhost:7687")
        self.assertEqual(manager.get_config(session_token).username, "neo4j")
        self.assertIsInstance(manager.get_service(session_token), FakeNeo4jService)

        self.assertTrue(manager.disconnect(session_token))
        self.assertFalse(manager.is_configured(session_token))
        with self.assertRaises(SessionNotConfiguredError):
            manager.get_service(session_token)

    @patch("neo4j_memory_mcp.session_manager.Neo4jService", FakeNeo4jService)
    def test_reconfigure_closes_previous_service(self) -> None:
        manager = SessionManager()
        manager.configure(
            "session-a",
            uri="bolt://localhost:7687",
            username="neo4j",
            password="secret",
            database="neo4j",
            read_only=True,
            fetch_size=1000,
            query_timeout_seconds=30,
        )
        first_service = manager.get_service("session-a")

        manager.configure(
            "session-a",
            uri="bolt://localhost:9999",
            username="neo4j",
            password="secret",
            database="other",
            read_only=False,
            fetch_size=500,
            query_timeout_seconds=10,
        )

        self.assertTrue(first_service.closed)
        self.assertEqual(manager.get_config("session-a").database, "other")


if __name__ == "__main__":
    unittest.main()
