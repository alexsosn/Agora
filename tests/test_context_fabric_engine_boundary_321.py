"""The MCP server and its engine are pinned together."""
from pathlib import Path
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1] / "plugins/context-fabric"


class EngineBoundaryTests(unittest.TestCase):
    def test_direct_engine_dependency_matches_reviewed_lock(self):
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        lock = tomllib.loads((ROOT / "uv.lock").read_text(encoding="utf-8"))
        engine = next(p for p in lock["package"] if p["name"] == "context-fabric")
        self.assertEqual(engine["version"], "0.6.0")
        self.assertIn("context-fabric==0.6.0", project["project"]["dependencies"])
        self.assertIn("cfabric-mcp==0.2.0", project["project"]["dependencies"])
        package = next(p for p in lock["package"] if p["name"] == "agora-context-fabric")
        self.assertIn({"name": "context-fabric"}, package["dependencies"])
        self.assertIn({"name": "context-fabric", "specifier": "==0.6.0"},
                      package["metadata"]["requires-dist"])


if __name__ == "__main__":
    unittest.main()
