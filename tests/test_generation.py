from __future__ import annotations

import json
import tomllib
import unittest
from pathlib import Path

import yaml

from scripts.check_plugin_releases import tracked_pins
from scripts.generate_marketplaces import (
    ROOT,
    check_outputs,
    release_to_semver,
    render_outputs,
)

PLUGIN_IDS = tuple(yaml.safe_load((ROOT / "registry/v1.3.yaml").read_text(encoding="utf-8"))["required_plugins"])
PLUGIN_METADATA = {plugin["id"]: plugin for plugin in yaml.safe_load((ROOT / "registry/plugins.yaml").read_text(encoding="utf-8"))["plugins"]}
PINS = {
    plugin_id: f"{pin.requirement}=={pin.version}"
    for plugin_id, pin in tracked_pins(ROOT).items()
}
CAL_PIN = (ROOT / "plugins/cal/runtime-constraints.txt").read_text(encoding="utf-8").strip()


class MarketplaceGenerationTests(unittest.TestCase):
    def test_release_to_semver(self):
        self.assertEqual(release_to_semver("v0.1"), "0.1.0")
        self.assertEqual(release_to_semver("v1.2.3"), "1.2.3")
        with self.assertRaises(ValueError):
            release_to_semver("next")

    def test_expected_native_artifacts_are_generated(self):
        outputs = {path.relative_to(ROOT) for path in render_outputs()}
        expected = {
            Path(".claude-plugin/marketplace.json"),
            Path(".agents/plugins/marketplace.json"),
        }
        for plugin_id in PLUGIN_IDS:
            expected.add(Path(f"plugins/{plugin_id}/.claude-plugin/plugin.json"))
            expected.add(Path(f"plugins/{plugin_id}/.codex-plugin/plugin.json"))
            expected.add(Path(f"plugins/{plugin_id}/.claude-plugin/mcp.json"))
            expected.add(Path(f"plugins/{plugin_id}/.codex-plugin/mcp.json"))
        self.assertEqual(outputs, expected)

    def test_committed_artifacts_are_fresh(self):
        self.assertEqual(check_outputs(), [])

    def test_codex_manifests_reference_packaged_icons(self):
        outputs = render_outputs()
        for plugin_id in PLUGIN_IDS:
            with self.subTest(plugin=plugin_id):
                plugin_root = ROOT / "plugins" / plugin_id
                interface = json.loads(
                    outputs[plugin_root / ".codex-plugin/plugin.json"]
                )["interface"]
                icon = PLUGIN_METADATA[plugin_id].get("icon")
                if icon is None:
                    self.assertNotIn("logo", interface)
                    self.assertNotIn("composerIcon", interface)
                else:
                    self.assertEqual(interface["logo"], icon)
                    self.assertEqual(interface["composerIcon"], icon)
                    self.assertTrue((plugin_root / icon).is_file())

    def test_marketplaces_follow_release_plugin_order(self):
        with (ROOT / "registry/v1.3.yaml").open("r", encoding="utf-8") as fh:
            scope = yaml.safe_load(fh)
        expected = scope["required_plugins"]
        for plugin in expected:
            root = ROOT / "plugins" / plugin
            self.assertEqual(json.loads((root / ".codex-plugin/plugin.json").read_text())["version"], "1.3.0")
            self.assertNotIn("version", json.loads((root / ".claude-plugin/plugin.json").read_text()))

        with (ROOT / ".claude-plugin/marketplace.json").open("r", encoding="utf-8") as fh:
            claude = json.load(fh)
        with (ROOT / ".agents/plugins/marketplace.json").open("r", encoding="utf-8") as fh:
            codex = json.load(fh)

        self.assertEqual([item["name"] for item in claude["plugins"]], expected)
        self.assertEqual([item["name"] for item in codex["plugins"]], expected)

    def test_codex_entries_use_native_local_source_and_policy(self):
        with (ROOT / ".agents/plugins/marketplace.json").open("r", encoding="utf-8") as fh:
            marketplace = json.load(fh)
        for entry in marketplace["plugins"]:
            self.assertEqual(entry["source"]["source"], "local")
            self.assertEqual(entry["source"]["path"], f"./plugins/{entry['name']}")
            self.assertEqual(entry["policy"]["installation"], "AVAILABLE")
            self.assertEqual(entry["policy"]["authentication"], "ON_INSTALL")
            self.assertEqual(entry["category"], "Education & Research")

    def test_claude_entries_use_local_plugin_roots(self):
        with (ROOT / ".claude-plugin/marketplace.json").open("r", encoding="utf-8") as fh:
            marketplace = json.load(fh)
        for entry in marketplace["plugins"]:
            self.assertEqual(entry["source"], f"./plugins/{entry['name']}")

    def test_claude_entries_omit_display_name_and_carry_category(self):
        # `claude plugin validate` (CLI 2.1.59) rejects "displayName" on a
        # marketplace plugin entry as an unrecognized key, even though the
        # published schema documents it. "category" is accepted.
        with (ROOT / ".claude-plugin/marketplace.json").open("r", encoding="utf-8") as fh:
            marketplace = json.load(fh)
        for entry in marketplace["plugins"]:
            self.assertNotIn("displayName", entry)
            self.assertEqual(entry["category"], "Education & Research")

    def test_claude_marketplace_description_lives_under_metadata(self):
        with (ROOT / "registry/marketplace.yaml").open("r", encoding="utf-8") as fh:
            expected = yaml.safe_load(fh)["description"]
        with (ROOT / ".claude-plugin/marketplace.json").open("r", encoding="utf-8") as fh:
            marketplace = json.load(fh)
        self.assertEqual(marketplace["metadata"]["description"], expected)
        self.assertNotIn("description", marketplace)

    def test_hosted_endpoint_matches_both_clients(self):
        for plugin_id in PLUGIN_IDS:
            plugin = PLUGIN_METADATA[plugin_id]
            if plugin["runtime"]["mode"] != "hosted":
                continue
            with self.subTest(plugin=plugin_id):
                endpoint = plugin["upstream"]["endpoint"]
                self.assertTrue(endpoint.startswith("https://"))
                root = ROOT / "plugins" / plugin_id
                claude = json.loads((root / ".claude-plugin/mcp.json").read_text())
                codex = json.loads((root / ".codex-plugin/mcp.json").read_text())
                self.assertEqual(claude[plugin_id], {"type": "http", "url": endpoint})
                server = codex["mcpServers"][plugin_id]
                self.assertEqual(server, plugin["runtime"]["launch"]["codex"])
                self.assertEqual(server["args"][-3:], ["--transport", "streamablehttp", endpoint])

    def test_all_manifests_reference_platform_specific_mcp_configs(self):
        for plugin_id in PLUGIN_IDS:
            with (ROOT / f"plugins/{plugin_id}/.claude-plugin/plugin.json").open(
                "r", encoding="utf-8"
            ) as fh:
                claude = json.load(fh)
            with (ROOT / f"plugins/{plugin_id}/.codex-plugin/plugin.json").open(
                "r", encoding="utf-8"
            ) as fh:
                codex = json.load(fh)
            self.assertEqual(claude["mcpServers"], "./.claude-plugin/mcp.json")
            self.assertEqual(codex["mcpServers"], "./.codex-plugin/mcp.json")

    def test_context_fabric_claude_mcp_uses_plugin_root(self):
        with (ROOT / "plugins/context-fabric/.claude-plugin/mcp.json").open(
            "r", encoding="utf-8"
        ) as fh:
            config = json.load(fh)
        self.assertEqual(set(config), {"context-fabric"})
        server = config["context-fabric"]
        self.assertEqual(server["command"], "uv")
        self.assertEqual(
            server["args"],
            [
                "run",
                "--locked",
                "--project",
                "${CLAUDE_PLUGIN_ROOT}",
                "agora-context-fabric-mcp",
                "--plugin-root",
                "${CLAUDE_PLUGIN_ROOT}",
            ],
        )

    def test_perseus_claude_mcp_runs_pinned_upstream_package(self):
        with (ROOT / "plugins/perseus/.claude-plugin/mcp.json").open(
            "r", encoding="utf-8"
        ) as fh:
            server = json.load(fh)["perseus"]
        self.assertEqual(server["command"], "uvx")
        self.assertEqual(
            server["args"],
            [
                "--constraint",
                "${CLAUDE_PLUGIN_ROOT}/runtime-constraints.txt",
                "--from",
                PINS["perseus"],
                "--with",
                'cryptography<43; platform_system == "Darwin" and platform_machine == "x86_64"',
                "perseus-mcp",
            ],
        )

    def test_sefaria_claude_mcp_uses_official_hosted_texts_endpoint(self):
        with (ROOT / "plugins/sefaria/.claude-plugin/mcp.json").open(
            "r", encoding="utf-8"
        ) as fh:
            server = json.load(fh)["sefaria"]
        self.assertEqual(
            server,
            {"type": "http", "url": "https://chat.sefaria.org/mcp"},
        )

    def test_sedra_claude_mcp_runs_bundled_adapter(self):
        with (ROOT / "plugins/sedra/.claude-plugin/mcp.json").open(
            "r", encoding="utf-8"
        ) as fh:
            server = json.load(fh)["sedra"]
        self.assertEqual(server["command"], "uv")
        self.assertEqual(
            server["args"],
            [
                "run",
                "--locked",
                "--project",
                "${CLAUDE_PLUGIN_ROOT}",
                "agora-sedra-mcp",
            ],
        )

    def test_codex_mcp_files_use_strict_stdio_shape(self):
        # tool_timeout_sec is Codex's per-server tool-call timeout (#182).
        allowed = {"type", "command", "args", "env", "cwd", "tool_timeout_sec"}
        for plugin_id in PLUGIN_IDS:
            with (ROOT / f"plugins/{plugin_id}/.codex-plugin/mcp.json").open(
                "r", encoding="utf-8"
            ) as fh:
                config = json.load(fh)
            self.assertEqual(set(config), {"mcpServers"})
            self.assertEqual(set(config["mcpServers"]), {plugin_id})
            server = config["mcpServers"][plugin_id]
            self.assertEqual(server["type"], "stdio")
            self.assertLessEqual(set(server), allowed)

    def test_context_fabric_codex_mcp_uses_plugin_relative_cwd(self):
        with (ROOT / "plugins/context-fabric/.codex-plugin/mcp.json").open(
            "r", encoding="utf-8"
        ) as fh:
            server = json.load(fh)["mcpServers"]["context-fabric"]
        self.assertEqual(server["cwd"], ".")
        self.assertEqual(server["command"], "uv")
        self.assertEqual(
            server["args"],
            [
                "run",
                "--locked",
                "--project",
                ".",
                "agora-context-fabric-mcp",
                "--plugin-root",
                ".",
            ],
        )

    def test_perseus_codex_mcp_runs_pinned_upstream_package(self):
        with (ROOT / "plugins/perseus/.codex-plugin/mcp.json").open(
            "r", encoding="utf-8"
        ) as fh:
            server = json.load(fh)["mcpServers"]["perseus"]
        self.assertEqual(server["command"], "uvx")
        self.assertEqual(
            server["args"],
            [
                "--constraint",
                "runtime-constraints.txt",
                "--from",
                PINS["perseus"],
                "--with",
                'cryptography<43; platform_system == "Darwin" and platform_machine == "x86_64"',
                "perseus-mcp",
            ],
        )

    def test_sefaria_codex_mcp_bridges_streamable_http_over_stdio(self):
        with (ROOT / "plugins/sefaria/.codex-plugin/mcp.json").open(
            "r", encoding="utf-8"
        ) as fh:
            server = json.load(fh)["mcpServers"]["sefaria"]
        self.assertEqual(server["command"], "uvx")
        self.assertEqual(
            server["args"],
            [
                "--constraint",
                "runtime-constraints.txt",
                "--from",
                PINS["sefaria"],
                "--with",
                "mcp>=1.17,<2",
                "mcp-proxy",
                "--transport",
                "streamablehttp",
                "https://chat.sefaria.org/mcp",
            ],
        )

    def test_sedra_codex_mcp_runs_bundled_adapter(self):
        with (ROOT / "plugins/sedra/.codex-plugin/mcp.json").open(
            "r", encoding="utf-8"
        ) as fh:
            server = json.load(fh)["mcpServers"]["sedra"]
        self.assertEqual(server["cwd"], ".")
        self.assertEqual(server["command"], "uv")
        self.assertEqual(
            server["args"],
            ["run", "--locked", "--project", ".", "agora-sedra-mcp"],
        )

    def test_cal_claude_mcp_runs_pinned_upstream_release(self):
        with (ROOT / "plugins/cal/.claude-plugin/mcp.json").open(
            "r", encoding="utf-8"
        ) as fh:
            server = json.load(fh)["cal"]
        self.assertEqual(server["command"], "uvx")
        self.assertEqual(
            server["args"],
            [
                "--constraint",
                "${CLAUDE_PLUGIN_ROOT}/runtime-constraints.txt",
                "--from",
                CAL_PIN,
                "cal-mcp",
            ],
        )

    def test_cal_codex_mcp_runs_pinned_upstream_release(self):
        with (ROOT / "plugins/cal/.codex-plugin/mcp.json").open(
            "r", encoding="utf-8"
        ) as fh:
            server = json.load(fh)["mcpServers"]["cal"]
        self.assertEqual(server["command"], "uvx")
        self.assertEqual(server["cwd"], ".")
        self.assertEqual(
            server["args"],
            [
                "--constraint",
                "runtime-constraints.txt",
                "--from",
                CAL_PIN,
                "cal-mcp",
            ],
        )

    def test_simtho_claude_mcp_runs_pinned_upstream_release(self):
        with (ROOT / "plugins/simtho/.claude-plugin/mcp.json").open(
            "r", encoding="utf-8"
        ) as fh:
            server = json.load(fh)["simtho"]
        self.assertEqual(server["command"], "uvx")
        self.assertEqual(
            server["args"],
            [
                "--constraint",
                "${CLAUDE_PLUGIN_ROOT}/runtime-constraints.txt",
                "--from",
                PINS["simtho"],
                "simtho-mcp",
                "--live",
            ],
        )

    def test_simtho_codex_mcp_runs_pinned_upstream_release(self):
        with (ROOT / "plugins/simtho/.codex-plugin/mcp.json").open(
            "r", encoding="utf-8"
        ) as fh:
            server = json.load(fh)["mcpServers"]["simtho"]
        self.assertEqual(server["command"], "uvx")
        self.assertEqual(server["cwd"], ".")
        self.assertEqual(
            server["args"],
            [
                "--constraint",
                "runtime-constraints.txt",
                "--from",
                PINS["simtho"],
                "simtho-mcp",
                "--live",
            ],
        )

    def test_context_fabric_project_declares_runtime_entrypoint_and_dependencies(self):
        with (ROOT / "plugins/context-fabric/pyproject.toml").open("rb") as fh:
            project = tomllib.load(fh)["project"]
        self.assertEqual(project["requires-python"], ">=3.13")
        self.assertIn("cfabric-mcp==0.1.9", project["dependencies"])
        self.assertIn("context-fabric==0.5.8", project["dependencies"])
        self.assertIn("PyYAML>=6.0,<7", project["dependencies"])
        self.assertEqual(
            project["scripts"]["agora-context-fabric-mcp"],
            "agora_context_fabric.server:main",
        )

    def test_antigravity_is_not_a_phase_2_output(self):
        for path in render_outputs():
            self.assertNotIn("antigravity", str(path).lower())


if __name__ == "__main__":
    unittest.main()
