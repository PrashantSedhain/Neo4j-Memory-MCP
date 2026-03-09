from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from neo4j_memory_mcp.memory import MemoryStore


class MemoryStoreTest(unittest.TestCase):
    def test_store_and_nested_retrieve(self) -> None:
        with TemporaryDirectory() as tmp:
            store = MemoryStore(Path(tmp), inline_limit_bytes=1)
            stored = store.store("read_cypher", {"rows": [{"name": "Trinity"}]}, always_store=True)
            self.assertTrue(stored.stored)
            self.assertEqual(store.get(f"{stored.memory_path}/rows/0/name"), "Trinity")


if __name__ == "__main__":
    unittest.main()
