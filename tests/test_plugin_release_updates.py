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
        self.assertEqual(updates.latest_release(payload), "0.10.0")

    def test_no_installable_release_fails_closed(self):
        with self.assertRaises(updates.PluginReleaseError):
            updates.latest_release({"releases": {"1.0.0": []}})

    def test_a_prerelease_pin_moves_to_newer_prereleases_and_to_the_final_release(self):
        def newest(*versions: str) -> str:
            payload = {"releases": {version: _release() for version in versions}}
            return updates.latest_release(payload, updates.parse_version("0.2.0rc1"))

        self.assertEqual(newest("0.2.0rc1"), "0.2.0rc1")
        self.assertEqual(newest("0.2.0rc9", "0.2.0rc10", "0.2.0b20"), "0.2.0rc10")
        self.assertEqual(newest("0.2.0rc2", "0.2.0"), "0.2.0")
        self.assertEqual(newest("0.2.0", "0.3.0a1"), "0.2.0")
        self.assertEqual(newest("0.1.0", "0.2.0rc2"), "0.2.0rc2")

    def test_packaged_plugins_are_tracked_or_experimental_with_manifest_pins(self):
        registry = yaml.safe_load((ROOT / "registry/plugins.yaml").read_text("utf-8"))
        tracked = updates.tracked_pins(ROOT)
        for plugin in registry["plugins"]:
            launches = plugin["runtime"]["launch"]
            packaged = {k: v for k, v in launches.items() if v.get("command") == "uvx"}
            plugin_id = plugin["id"]
            if plugin_id in tracked:
                self.assertTrue(packaged, plugin_id)
                continue
            if not packaged:
                continue
            # Automated proposals require a live Codex smoke and recorded run ID.
            # Manifest-only integrations must keep an explicit, reproducible pin.
            for client, evidence in plugin["verification"]["clients"].items():
                with self.subTest(plugin=plugin_id, client=client):
                    self.assertEqual(evidence["status"], "experimental")
                    checks = evidence["checks"]
                    self.assertEqual([c["check_id"] for c in checks], [f"manifest/{plugin_id}-{client}"])
                    if client not in packaged:
                        continue
                    args = packaged[client]["args"]
                    pin = args[args.index("--from") + 1]
                    self.assertRegex(pin, r"^[^= ]+==[0-9][^= ]*$")
                    inputs = checks[0]["inputs"]
                    self.assertIn(pin, inputs["resolution"])
                    self.assertEqual(inputs["environment"]["kind"], "uv-constraints")
                    snapshot = ROOT / inputs["environment"]["path"]
                    self.assertIn(re.sub(r"\[[^]]+\]", "", pin), snapshot.read_text("utf-8").splitlines())

    def test_one_plugin_can_be_checked_alone(self):
        asked: list[str] = []

        def fetch(package: str) -> dict:
            asked.append(package)
            return {"releases": {"99.0.0": _release()}}

        found = updates.find_updates(ROOT, fetch=fetch, plugin_id="ontotf")
        self.assertEqual(asked, ["ontotf"])
        self.assertEqual([(item.requirement, item.latest) for item in found], [("ontotf[mcp]", "99.0.0")])
        with self.assertRaises(updates.PluginReleaseError):
            updates.find_updates(ROOT, fetch=fetch, plugin_id="sedra")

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
        for source in (ROOT / "plugins").glob("*/runtime-requirements.in"):
            shutil.copy2(source, self.root / source.relative_to(ROOT))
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

    def move(self, plugin_id: str, **options) -> str:
        pin = updates.tracked_pins(ROOT)[plugin_id]
        before = yaml.safe_load(self.registry.read_text("utf-8"))["plugins"]
        updates.apply_update(
            self.root, updates.Update(plugin_id, pin.requirement, pin.version, "99.0.0"), **options
        )
        self.assertEqual(updates.tracked_pins(self.root)[plugin_id].version, "99.0.0")
        after = yaml.safe_load(self.registry.read_text("utf-8"))["plugins"]
        for original, updated in zip(before, after, strict=True):
            if original["id"] == plugin_id:
                self.assertNotIn(f"{pin.requirement}=={pin.version}", str(updated))
            else:
                self.assertEqual(original, updated, original["id"])
        self.assertEqual(validate_registry(self.root), [])
        return (self.root / f"plugins/{plugin_id}/runtime-constraints.txt").read_text("utf-8")

    def test_a_dependency_snapshot_is_compiled_again(self):
        def compile_snapshot(root: Path, plugin_id: str) -> None:
            folder = root / "plugins" / plugin_id
            lines = (folder / "runtime-requirements.in").read_text("utf-8").splitlines()
            (folder / "runtime-constraints.txt").write_text(f"dep==1.0\n{lines[0]}\n", "utf-8")

        for plugin_id, package in (("perseus", "perseus-mcp"), ("sefaria", "mcp-proxy")):
            with self.subTest(plugin=plugin_id):
                snapshot = self.move(plugin_id, compile_snapshot=compile_snapshot)
                self.assertEqual(snapshot, f"dep==1.0\n{package}==99.0.0\n")

    def test_a_snapshot_without_the_new_release_fails_closed(self):
        with self.assertRaises(updates.PluginReleaseError):
            self.move("perseus", compile_snapshot=lambda root, plugin_id: None)

    def test_a_failed_resolution_leaves_the_requirements_unchanged(self):
        def fail(root: Path, plugin_id: str) -> None:
            raise updates.PluginReleaseError("no solution")

        path = self.root / "plugins/perseus/runtime-requirements.in"
        before = path.read_bytes()
        with self.assertRaisesRegex(updates.PluginReleaseError, "no solution"):
            self.move("perseus", compile_snapshot=fail)
        self.assertEqual(path.read_bytes(), before)

    def test_a_plugin_that_constrains_only_a_dependency_keeps_that_constraint(self):
        before = (ROOT / "plugins/ontotf/runtime-constraints.txt").read_text("utf-8")
        self.assertEqual(self.move("ontotf"), before)

    def test_release_links_point_to_the_package_that_moved(self):
        pin = updates.tracked_pins(ROOT)["sefaria"]
        body = updates.pr_body(
            ROOT, [updates.Update("sefaria", pin.requirement, pin.version, "99.0.0")]
        )
        self.assertIn("https://github.com/sparfenyuk/mcp-proxy/releases/tag/v99.0.0", body)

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
    def test_live_evidence_names_the_pinned_version(self):
        for plugin_id, pin in updates.tracked_pins(ROOT).items():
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
            *(ROOT / "plugins").glob("*/skills/*/SKILL.md"),
        ]
        for plugin_id, pin in updates.tracked_pins(ROOT).items():
            repository = re.escape(pin.repository)
            pattern = re.compile(
                rf"{re.escape(pin.package)}(?:\[\w+\])?==\d+\.\d+\.\d+"
                rf"|{repository}/(?:blob|releases/tag|tree)/v\d"
            )
            for path in [*files, ROOT / "plugins" / plugin_id / "README.md"]:
                if path.name == Path(__file__).name or not path.exists():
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

    def test_a_broken_release_holds_back_only_its_own_plugin(self):
        for job in (self.jobs["check"], self.jobs["propose"]):
            self.assertFalse(job["strategy"]["fail-fast"])
        self.assertIn("!cancelled()", self.jobs["propose"]["if"])

    def test_it_only_proposes(self):
        self.assertIn("schedule:", self.text)
        self.assertIn("workflow_dispatch:", self.text)
        self.assertNotIn("gh pr merge", self.text)
        self.assertNotIn("--auto", self.text)
        self.assertNotIn("gh release", self.text)


class WorkflowStepCase(unittest.TestCase):
    """Run the workflow's own scripts against a local origin with a stubbed `gh`."""

    BRANCH = "automation/plugin-releases-cal"
    PIN = "plugins/cal/.codex-plugin/mcp.json"

    def setUp(self):
        if os.name == "nt" or not shutil.which("jq"):
            self.skipTest("the workflow runs on Linux with bash and jq")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.jobs = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]
        self.checkout = self.tmp / "checkout"
        self.prs: list[dict] = []

        self.origin = self.tmp / "origin"
        self.origin.mkdir()
        self.git("init", "-q")
        self.git("checkout", "-q", "-b", "main")
        self.commit(
            {
                self.PIN: "cal-mcp==1.0.0",
                "plugins/other/.codex-plugin/mcp.json": "other==1.0.0",
                "scripts/tool.py": "print('a script that a release update never touches')",
            }
        )

        stubs = self.tmp / "bin"
        stubs.mkdir()
        for name, body in {
            "python": f"echo cal-mcp==2.0.0 > {self.PIN}\necho cal 2.0.0",
            "gh": f"""echo "$*" >> "{self.tmp}/gh.log"
[[ "$2" != list ]] || jq -r "${{@: -1}}" "{self.tmp}/prs.json\"""",
        }.items():
            (stubs / name).write_text(f"#!/bin/bash\n{body}\n", encoding="utf-8")
            (stubs / name).chmod(0o755)
        self.env = {
            **os.environ,
            "PATH": f"{stubs}{os.pathsep}{os.environ['PATH']}",
            "BRANCH": self.BRANCH,
            "GITHUB_OUTPUT": str(self.tmp / "output"),
            "RUNNER_TEMP": str(self.tmp),
            "PLUGIN": "cal",
        }

    def git(self, *args: str, cwd: Path | None = None) -> str:
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        return subprocess.run(
            ["git", *identity, *args],
            cwd=cwd or self.origin,
            check=True,
            capture_output=True,
            text=True,
        ).stdout

    def commit(self, files: dict[str, str]) -> str:
        for name, text in files.items():
            path = self.origin / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"{text}\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "change")
        return self.git("rev-parse", "HEAD").strip()

    def run_step(self, script: str) -> int:
        (self.tmp / "prs.json").write_text(json.dumps(self.prs), encoding="utf-8")
        if not self.checkout.exists():
            self.git("clone", "-q", str(self.origin), str(self.checkout))
        return subprocess.run(
            ["bash", "-c", script], cwd=self.checkout, env=self.env, capture_output=True
        ).returncode


class DiscoverStepTests(WorkflowStepCase):
    def propose(self, version: str = "2.0.0", fork: bool = False) -> None:
        self.prs = [{"title": f"Update cal to {version}", "isCrossRepository": fork}]

    def run_discovery(self) -> int:
        steps = self.jobs["check"]["steps"]
        return self.run_step(next(s["run"] for s in steps if s.get("id") == "update"))

    def discover(self) -> str:
        self.assertEqual(self.run_discovery(), 0)
        lines = (self.tmp / "output").read_text(encoding="utf-8").splitlines()
        return dict(line.split("=", 1) for line in lines)["updated"]

    def test_a_new_release_is_proposed(self):
        self.assertEqual(self.discover(), "cal 2.0.0")
        title = (self.checkout / "proposal/title").read_text(encoding="utf-8")
        self.assertEqual(title, "Update cal to 2.0.0\n")

    def test_a_release_with_an_open_or_closed_pull_request_is_not_repeated(self):
        self.propose()
        self.assertEqual(self.discover(), "")

    def test_a_skipped_release_does_not_hide_the_next_one(self):
        self.propose("2.0.0-rc.1")
        self.assertEqual(self.discover(), "cal 2.0.0")

    def test_a_pull_request_from_a_fork_does_not_count(self):
        self.propose(fork=True)
        self.assertEqual(self.discover(), "cal 2.0.0")

    def test_an_unreadable_pull_request_list_stops_the_job(self):
        self.propose()
        self.prs = "not a list"
        self.assertNotEqual(self.run_discovery(), 0)


class ProposeStepTests(WorkflowStepCase):
    def propose(self, *change: str) -> int:
        """Apply a change in a scratch clone and hand its patch to the propose step."""
        scratch = self.tmp / "scratch"
        self.git("clone", "-q", str(self.origin), str(scratch))
        subprocess.run(["bash", "-c", *change], cwd=scratch, check=True)
        self.git("add", "-A", cwd=scratch)
        patch = self.git("diff", "--cached", "--binary", "--no-renames", cwd=scratch)
        (self.tmp / "proposal").mkdir()
        (self.tmp / "proposal/changes.patch").write_text(patch, encoding="utf-8")
        (self.tmp / "proposal/title").write_text("Update cal to 2.0.0\n", encoding="utf-8")
        (self.tmp / "proposal/body.md").write_text("body\n", encoding="utf-8")
        return self.run_step(self.jobs["propose"]["steps"][-1]["run"])

    def pushed(self) -> bool:
        return self.BRANCH in self.git("branch", "--list", self.BRANCH)

    def gh_calls(self) -> str:
        return (self.tmp / "gh.log").read_text(encoding="utf-8")

    def test_a_pin_change_is_pushed_and_opened_as_a_pull_request(self):
        self.prs = [{"number": 7, "isCrossRepository": True}]
        self.assertEqual(self.propose(f"echo cal-mcp==2.0.0 > {self.PIN}"), 0)
        self.assertTrue(self.pushed())
        self.assertIn("pr create", self.gh_calls())
        self.assertNotIn("pr edit", self.gh_calls())

    def test_an_open_proposal_is_refreshed(self):
        self.prs = [{"number": 7, "isCrossRepository": False}]
        self.assertEqual(self.propose(f"echo cal-mcp==2.0.0 > {self.PIN}"), 0)
        self.assertIn("pr edit 7", self.gh_calls())

    def test_a_change_outside_the_pins_is_not_pushed(self):
        self.assertNotEqual(self.propose("echo changed >> scripts/tool.py"), 0)
        self.assertFalse(self.pushed())

    def test_another_plugins_pin_is_not_pushed(self):
        change = "echo other==2.0.0 > plugins/other/.codex-plugin/mcp.json"
        self.assertNotEqual(self.propose(change), 0)
        self.assertFalse(self.pushed())

    def test_no_update_is_not_an_error(self):
        self.assertEqual(self.run_step(self.jobs["propose"]["steps"][-1]["run"]), 0)
        self.assertFalse(self.pushed())

    def test_a_script_moved_onto_a_pin_path_is_not_pushed(self):
        move = "mv scripts/tool.py plugins/cal/runtime-constraints.txt"
        self.assertNotEqual(self.propose(move), 0)
        self.assertFalse(self.pushed())


if __name__ == "__main__":
    unittest.main()
