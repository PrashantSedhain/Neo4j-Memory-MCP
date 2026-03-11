from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from neo4j_memory_mcp.memory import MemoryStore


class MemoryStoreTest(unittest.TestCase):
    def test_store_and_nested_retrieve(self) -> None:
        with TemporaryDirectory() as tmp:
            store = MemoryStore(Path(tmp), inline_limit_bytes=1)
            stored = store.store("session-a", "read_cypher", {"rows": [{"name": "Trinity"}]}, always_store=True)
            self.assertTrue(stored.stored)
            self.assertEqual(store.get("session-a", f"{stored.memory_path}/rows/0/name"), "Trinity")

    def test_session_isolation(self) -> None:
        with TemporaryDirectory() as tmp:
            store = MemoryStore(Path(tmp), inline_limit_bytes=1)
            stored = store.store("session-a", "read_cypher", {"rows": [{"name": "Trinity"}]}, always_store=True)

            self.assertEqual(store.get("session-a", stored.memory_path)["rows"][0]["name"], "Trinity")
            with self.assertRaises(FileNotFoundError):
                store.get("session-b", stored.memory_path)

    def test_store_sanitizes_and_truncates_memory_file_name(self) -> None:
        with TemporaryDirectory() as tmp:
            store = MemoryStore(Path(tmp), inline_limit_bytes=1)
            long_name = "MATCH (n) RETURN n " * 40

            stored = store.store("session-a", long_name, {"rows": [1]}, always_store=True)

            self.assertLess(len(stored.memory_path), 96)
            self.assertNotIn(" ", stored.memory_path)
            self.assertNotIn("(", stored.memory_path)
            self.assertNotIn(")", stored.memory_path)
            self.assertRegex(stored.memory_path, r"^[A-Za-z0-9._-]+-[0-9a-f-]{36}$")
            self.assertEqual(store.get("session-a", stored.memory_path)["rows"], [1])


if __name__ == "__main__":
    unittest.main()
