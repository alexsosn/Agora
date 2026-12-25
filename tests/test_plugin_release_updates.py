"""Plugin updates reach users on merge, without a marketplace release."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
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

    def test_a_package_whose_name_ends_the_same_way_keeps_its_pin(self):
        text = self.registry.read_text(encoding="utf-8")
        old, longer = f"cal-mcp=={self.old}", f"other-cal-mcp=={self.old}"
        self.registry.write_text(
            text.replace(f"resolution: [{old}]", f"resolution: [{old}, {longer}]", 1),
            encoding="utf-8",
        )
        self.apply()
        self.assertTrue(longer in self.registry.read_text(encoding="utf-8"))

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
            "startup only": _report("99.0.0", startup_only=True),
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

    def test_tracked_pins_and_release_links_are_not_in_hand_written_files(self):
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
        script = propose["steps"][-1]["run"]
        self.assertLess(script.index("--name-only"), script.index("git push"))

    def test_it_only_proposes(self):
        self.assertIn("schedule:", self.text)
        self.assertIn("workflow_dispatch:", self.text)
        self.assertNotIn("gh pr merge", self.text)
        self.assertNotIn("--auto", self.text)
        self.assertNotIn("gh release", self.text)


@unittest.skipIf(os.name == "nt", "the workflow runs in bash on Linux")
class DiscoverStepTests(unittest.TestCase):
    """Run the workflow's own discovery script with stubbed `python` and `gh`."""

    BRANCH = "automation/plugin-releases"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        steps = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["check"]["steps"]
        self.script = next(step["run"] for step in steps if step.get("id") == "discover")

        self.origin = self.tmp / "origin"
        self.origin.mkdir()
        self.git("init", "-q")
        self.git("checkout", "-q", "-b", "main")
        self.commit({"cal": "cal-mcp==1.0.0", "other": "other==1.0.0"})

        stubs = self.tmp / "bin"
        stubs.mkdir()
        pin = "plugins/cal/runtime-constraints.txt"
        for name, body in {
            "python": f"echo cal-mcp==2.0.0 > {pin}\necho cal",
            "gh": f'cat "{self.tmp}/pr-heads"',
        }.items():
            (stubs / name).write_text(f"#!/bin/bash\n{body}\n", encoding="utf-8")
            (stubs / name).chmod(0o755)
        self.env = {**os.environ, "PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}"}

    def git(self, *args: str) -> str:
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        return subprocess.run(
            ["git", *identity, *args], cwd=self.origin, check=True, capture_output=True, text=True
        ).stdout.strip()

    def commit(self, pins: dict[str, str]) -> str:
        for plugin, pin in pins.items():
            path = self.origin / "plugins" / plugin / "runtime-constraints.txt"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"{pin}\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "pins")
        return self.git("rev-parse", "HEAD")

    def propose(self) -> str:
        self.git("checkout", "-q", "-b", self.BRANCH)
        head = self.commit({"cal": "cal-mcp==2.0.0"})
        self.git("checkout", "-q", "main")
        return head

    def discover(self, *pr_heads: str) -> str:
        (self.tmp / "pr-heads").write_text("".join(f"{h}\n" for h in pr_heads), "utf-8")
        checkout, output = self.tmp / "checkout", self.tmp / "output"
        subprocess.run(["git", "clone", "-q", str(self.origin), str(checkout)], check=True)
        env = {**self.env, "BRANCH": self.BRANCH, "GITHUB_OUTPUT": str(output)}
        subprocess.run(
            ["bash", "-c", self.script], cwd=checkout, env=env, check=True, capture_output=True
        )
        return dict(line.split("=", 1) for line in output.read_text("utf-8").splitlines())["plugins"]

    def test_a_new_release_is_proposed(self):
        self.assertEqual(self.discover(), "cal")

    def test_a_release_with_an_open_or_closed_pull_request_is_not_repeated(self):
        self.assertEqual(self.discover(self.propose()), "")

    def test_a_release_whose_pull_request_was_never_created_is_retried(self):
        self.propose()
        self.assertEqual(self.discover("0" * 40), "cal")

    def test_another_plugins_pin_does_not_bring_a_skipped_release_back(self):
        head = self.propose()
        self.commit({"other": "other==1.0.1"})
        self.assertEqual(self.discover(head), "")


if __name__ == "__main__":
    unittest.main()
