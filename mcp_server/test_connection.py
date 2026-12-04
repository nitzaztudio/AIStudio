import unittest
from api_client import get, identifier

class TestFoundation(unittest.TestCase):
    def test_health(self):
        self.assertEqual(get("/api/system/health")["status"], "ok")
    def test_projects(self):
        self.assertIsInstance(get("/api/projects", frontend=True), list)
    def test_block_mutating_get(self):
        with self.assertRaises(ValueError):
            get("/api/generations/clear-finished")
    def test_invalid_id(self):
        with self.assertRaises(ValueError):
            identifier("../secret")

if __name__ == "__main__":
    unittest.main()
