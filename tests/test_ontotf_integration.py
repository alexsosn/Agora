"""Agora-owned launch and discovery contract for the independent ontoTF MCP."""
import json
import unittest
from pathlib import Path

import yaml

from scripts.smoke_mcp_plugin import ROOT, SMOKE_CASES, load_plugin_connection


PIN = "51f18f30efaf5479e0db2bb3d7d494754d31f9e6"
REQUIREMENT = f"ontotf[mcp] @ git+https://github.com/alexsosn/ontoTF.git@{PIN}"


class OntoTFIntegrationTests(unittest.TestCase):
    def test_candidate_scope_preserves_published_scope(self):
        old = yaml.safe_load((ROOT / "registry/v0.1.yaml").read_text())
        candidate = yaml.safe_load((ROOT / "registry/v1.1.yaml").read_text())
        self.assertNotIn("ontotf", old["required_plugins"])
        self.assertIn("ontotf", candidate["required_plugins"])
        self.assertIn("context-fabric", candidate["required_plugins"])

    def test_generated_client_launches_use_same_immutable_upstream_pin(self):
        for client in ("claude", "codex"):
            with self.subTest(client=client):
                launch = load_plugin_connection("ontotf", client=client)
                self.assertEqual(launch.transport, "stdio")
                self.assertEqual(launch.command, "uvx")
                self.assertEqual(launch.args[launch.args.index("--from") + 1], REQUIREMENT)
                self.assertEqual(launch.args[-1], "ontotf-mcp")
                self.assertEqual(launch.args[launch.args.index("--python") + 1], "3.12")
                self.assertEqual(launch.cwd, ROOT / "plugins/ontotf")
                self.assertEqual(
                    Path(launch.args[launch.args.index("--constraint") + 1]).name,
                    "runtime-constraints.txt",
                )

    def test_independent_plugin_is_discoverable_alongside_context_fabric(self):
        for relative in (".claude-plugin/marketplace.json", ".agents/plugins/marketplace.json"):
            marketplace = json.loads((ROOT / relative).read_text())
            self.assertTrue({"ontotf", "context-fabric"} <= {p["name"] for p in marketplace["plugins"]})
        case = SMOKE_CASES["ontotf"]
        self.assertEqual(case.tool_call[0], "ontotf_find_by_target")
        self.assertIn("ontotf_correspondences", case.expected_tools)


if __name__ == "__main__":
    unittest.main()
