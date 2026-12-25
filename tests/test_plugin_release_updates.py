"""Plugin updates reach users on merge, without a marketplace release."""

from __future__ import annotations

import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from scripts import check_plugin_releases as updates
from scripts.generate_marketplaces import ROOT, render_outputs
from scripts.validate_registry import validate_registry

WORKFLOW = ROOT / ".github/workflows/plugin-release-updates.yml"


def _release(*, yanked: bool = False) -> list[dict]:
    return [{"filename": "x.whl", "yanked": yanked}]


def _report(version: str, **changes) -> dict:
    report = {
        "status": "ok",
        "plugin": "cal",
        "client": "codex",
        "tool_count": 41,
        "github": {"run_id": "123456"},
        "launch": {"args": ["--from", f"cal-mcp=={version}", "cal-mcp"]},
    }
    report.update(changes)
    return report


class ClientDeliveryTests(unittest.TestCase):
    def test_claude_manifests_leave_the_version_to_the_marketplace_commit(self):
        # Claude Code keeps the cached copy while this string is unchanged, so a
        # shared marketplace version would hide every merged plugin update.
        for path, text in render_outputs().items():
            if path.match(".claude-plugin/plugin.json"):
                with self.subTest(plugin=path.parent.parent.name):
                    self.assertNotIn("version", json.loads(text))

    def test_claude_marketplace_entries_do_not_pin_a_version_either(self):
        catalog = json.loads(
            (ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8")
        )
        for entry in catalog["plugins"]:
            self.assertNotIn("version", entry)


class ReleaseSelectionTests(unittest.TestCase):
    def test_highest_stable_installable_release_wins(self):
        payload = {
            "releases": {
                "0.9.0": _release(),
                "0.10.0": _release(),
                "0.11.0": _release(yanked=True),
                "0.12.0": [],
                "1.0.0-rc.1": _release(),
                "1.0.0rc1": _release(),
            }
        }
        self.assertEqual(str(updates.latest_stable(payload)), "0.10.0")

    def test_no_installable_release_fails_closed(self):
        with self.assertRaises(updates.PluginReleaseError):
            updates.latest_stable({"releases": {"1.0.0": []}})

    def test_only_opted_in_plugins_are_looked_up(self):
        asked: list[str] = []

        def fetch(package: str) -> dict:
            asked.append(package)
            return {"releases": {"0.0.1": _release()}}

        self.assertEqual(updates.find_updates(ROOT, fetch=fetch), [])
        self.assertEqual(
            asked, [pin.package for pin in updates.tracked_pins(ROOT).values()]
        )
        self.assertIn("cal-mcp", asked)


class ProposalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        shutil.copytree(ROOT / "registry", self.root / "registry")
        shutil.copytree(ROOT / ".github/workflows", self.root / ".github/workflows")
        (self.root / "tests").mkdir()
        shutil.copy2(ROOT / "tests/test_generation.py", self.root / "tests")
        registry = yaml.safe_load((ROOT / "registry/plugins.yaml").read_text("utf-8"))
        for relative in set(re.findall(r"'path': '([^']+)'", str(registry))):
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / relative, target)
        self.registry = self.root / "registry/plugins.yaml"
        self.old = updates.tracked_pins(ROOT)["cal"].version

    def apply(self, version: str = "99.0.0") -> None:
        updates.apply_update(self.root, updates.Update("cal", "cal-mcp", self.old, version))

    def test_update_moves_every_cal_pin_and_nothing_else(self):
        before = self.registry.read_text(encoding="utf-8").splitlines()
        self.apply()
        after = self.registry.read_text(encoding="utf-8").splitlines()
        self.assertEqual(updates.tracked_pins(self.root)["cal"].version, "99.0.0")
        self.assertEqual(
            (self.root / "plugins/cal/runtime-constraints.txt").read_text("utf-8"),
            "cal-mcp==99.0.0\n",
        )
        self.assertNotIn(f"cal-mcp=={self.old}", "\n".join(after))
        self.assertEqual(len(before), len(after))
        for old, new in zip(before, after):
            if old != new:
                self.assertRegex(new, r"cal-mcp==99\.0\.0|plugins/cal/runtime-constraints\.txt")
        self.assertEqual(validate_registry(self.root), [])

    def test_stale_expected_version_fails_closed(self):
        with self.assertRaises(updates.PluginReleaseError):
            updates.apply_update(
                self.root, updates.Update("cal", "cal-mcp", "0.0.1", "99.0.0")
            )

    def test_passing_smoke_of_the_new_pin_becomes_the_evidence(self):
        self.apply()
        updates.record_evidence(self.root, _report("99.0.0"))
        self.assertEqual(
            updates.evidence(self.root, "cal"),
            {"package": "cal-mcp", "version": "99.0.0", "tools": "41", "run": "123456"},
        )
        self.assertEqual(validate_registry(self.root), [])

    def test_unusable_smoke_reports_are_refused(self):
        self.apply()
        for name, report in {
            "failed": _report("99.0.0", status="error"),
            "other version": _report(self.old),
            "other client": _report("99.0.0", client="claude"),
            "not from CI": _report("99.0.0", github={"run_id": None}),
            "no tools": _report("99.0.0", tool_count=0),
        }.items():
            with self.subTest(name), self.assertRaises(updates.PluginReleaseError):
                updates.record_evidence(self.root, report)


class CommittedStateTests(unittest.TestCase):
    def test_verified_codex_status_was_observed_on_the_pinned_version(self):
        plugins = {
            item["id"]: item
            for item in yaml.safe_load(
                (ROOT / "registry/plugins.yaml").read_text(encoding="utf-8")
            )["plugins"]
        }
        for plugin_id, pin in updates.tracked_pins(ROOT).items():
            if plugins[plugin_id]["verification"]["clients"]["codex"]["status"] == "verified":
                with self.subTest(plugin=plugin_id):
                    self.assertEqual(updates.evidence(ROOT, plugin_id)["version"], pin.version)

    def test_tracked_versions_are_not_repeated_in_hand_written_files(self):
        # Anything listed here would need a manual edit for every upstream release.
        files = [
            ROOT / "README.md",
            ROOT / "registry/providers.yaml",
            ROOT / "scripts/generate_plugin_docs.py",
            *(ROOT / "wiki/guides").glob("*.md"),
            *(ROOT / "wiki/guides/first-success").glob("*.md"),
            *(ROOT / "tests").glob("test_*.py"),
        ]
        for plugin_id, pin in updates.tracked_pins(ROOT).items():
            repository = re.escape(pin.repository)
            pattern = re.compile(
                rf"{re.escape(pin.package)}==\d+\.\d+\.\d+"
                rf"|{repository}/(?:blob|releases/tag|tree)/v\d"
            )
            for path in [*files, ROOT / "plugins" / plugin_id / "README.md"]:
                if path.name == Path(__file__).name:
                    continue
                with self.subTest(plugin=plugin_id, path=str(path.relative_to(ROOT))):
                    self.assertNotRegex(path.read_text(encoding="utf-8"), pattern)


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.text = WORKFLOW.read_text(encoding="utf-8")
        self.jobs = yaml.safe_load(self.text)["jobs"]

    def test_candidate_code_never_runs_with_a_write_token(self):
        check, propose = self.jobs["check"], self.jobs["propose"]
        self.assertEqual(check["permissions"], {"contents": "read", "pull-requests": "read"})
        self.assertIn("smoke_mcp_plugin.py", str(check))
        self.assertFalse(check["steps"][0]["with"]["persist-credentials"])
        self.assertEqual(
            propose["permissions"], {"contents": "write", "pull-requests": "write"}
        )
        self.assertNotIn("smoke_mcp_plugin.py", str(propose))

    def test_it_only_proposes(self):
        self.assertIn("schedule:", self.text)
        self.assertIn("workflow_dispatch:", self.text)
        self.assertNotIn("gh pr merge", self.text)
        self.assertNotIn("--auto", self.text)
        self.assertNotIn("gh release", self.text)


if __name__ == "__main__":
    unittest.main()
