"""Post-1.0 CAL-MCP marketplace contract: versioned source and native launches."""

from __future__ import annotations

import json
import unittest
import yaml

from scripts.generate_marketplaces import ROOT, check_outputs, render_outputs

PIN = (ROOT / "plugins/cal/runtime-constraints.txt").read_text(encoding="utf-8").strip()


def _yaml(name: str) -> dict:
    return yaml.safe_load((ROOT / "registry" / name).read_text(encoding="utf-8"))


class CalPluginRegistrationTests(unittest.TestCase):
    def test_post_one_scope_adds_cal_without_mutating_frozen_scope(self) -> None:
        old = _yaml("v0.1.yaml")
        new = _yaml("v1.2.yaml")
        self.assertEqual(old["required_plugins"], ["context-fabric", "perseus", "sefaria", "sedra"])
        self.assertEqual(new["release"], "v1.2")
        self.assertEqual(
            new["required_plugins"],
            ["context-fabric", "perseus", "sefaria", "sedra", "cal", "ontotf", "simtho", "sefaria-developers"],
        )
        self.assertEqual(new["required_resources"], old["required_resources"])

    def test_cal_registry_identity_and_low_risk_evidence(self) -> None:
        plugins = _yaml("plugins.yaml")["plugins"]
        plugin = next(item for item in plugins if item["id"] == "cal")
        providers = _yaml("providers.yaml")["providers"]
        provider = next(item for item in providers if item["id"] == "cal")
        self.assertEqual(plugin["upstream"]["repository"], "alexsosn/CAL-MCP")
        self.assertRegex(PIN, r"^cal-mcp==\d+\.\d+\.\d+$")
        self.assertEqual(plugin["runtime"]["mode"], "local")
        self.assertEqual(plugin["data_mode"], "remote")
        self.assertEqual(plugin["licenses"]["software"], "MIT")
        self.assertEqual(plugin["licenses"]["data"], "upstream-dependent")
        self.assertEqual(provider["plugin"], "cal")
        self.assertEqual(provider["health"]["status"], "observed-operational")
        self.assertEqual(plugin["verification"]["status"], "community")
        for client in ("claude", "codex"):
            self.assertEqual(
                plugin["verification"]["clients"][client]["status"],
                "verified" if client == "codex" else "community",
            )
            self.assertEqual(plugin["verification"]["clients"][client]["transport"], "stdio")
            launch = plugin["runtime"]["launch"][client]
            self.assertEqual(launch["command"], "uvx")
            self.assertEqual(launch["args"][-3:], ["--from", PIN, "cal-mcp"])

    def test_generated_client_artifacts_are_in_post_one_scope(self) -> None:
        outputs = render_outputs()
        for client in ("claude", "codex"):
            artifact = ROOT / f"plugins/cal/.{client}-plugin/mcp.json"
            self.assertIn(artifact, outputs)
            actual = json.loads(artifact.read_text(encoding="utf-8"))
            target = actual["cal"] if client == "claude" else actual["mcpServers"]["cal"]
            self.assertEqual(target["command"], "uvx")
            self.assertEqual(target["args"][-3:], ["--from", PIN, "cal-mcp"])
        self.assertEqual(check_outputs(), [])

    def test_cal_user_docs_distinguish_client_specific_live_evidence(self) -> None:
        compatibility = (ROOT / "wiki/guides/compatibility.md").read_text(
            encoding="utf-8"
        )
        installation = (ROOT / "wiki/guides/installation.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("| CAL-MCP |", compatibility)
        self.assertIn("**Community**", compatibility)
        cal_row = next(line for line in compatibility.splitlines() if line.startswith("| CAL-MCP |"))
        self.assertIn("**Verified**", cal_row)
        self.assertIn("plugins/cal.md", cal_row)
        self.assertIn("mcp-live/cal-codex", compatibility)
        self.assertIn("cal@agora", installation)
        plugin_page = (ROOT / "wiki/guides/plugins/cal.md").read_text(encoding="utf-8")
        self.assertIn(f"`{PIN}`", plugin_page)
        self.assertRegex(plugin_page, r"/actions/runs/\d+")

    def test_upstream_one_call_smoke_contract_is_only_one_cal_lookup(self) -> None:
        guidance = (ROOT / "plugins" / "cal" / "README.md").read_text(encoding="utf-8")
        self.assertIn("(runtime-constraints.txt)", guidance.split("## First successful use")[0])
        self.assertIn("cal_lexicon_lookup", guidance)
        self.assertIn('"query": "br"', guidance)
        self.assertIn('"lemma_key": "br N"', guidance)
        self.assertIn("one CAL", guidance)
        self.assertIn("upstream-dependent", guidance)

        workflow = (ROOT / ".github/workflows/cal-mcp-smoke.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn('CAL_MCP_LIVE_SMOKE_MAX_ATTEMPTS: "25"', workflow)
        self.assertIn("workflow_dispatch:", workflow)
        self.assertNotIn("\n  push:", workflow)
        self.assertNotIn("CAL_MCP_LIVE_SMOKE_REPORT_PATH", workflow)
        self.assertIn("mcp-smoke-cal.json", workflow)
        self.assertIn("mcp-live/cal-codex", workflow)


if __name__ == "__main__":
    unittest.main()
