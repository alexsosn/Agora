#!/usr/bin/env python3
"""Move opted-in plugins to newer PyPI releases of their upstream package.

A plugin opts in with ``release_tracking: {mode: pypi, package: NAME}`` in
``registry/plugins.yaml``. A plugin with a ``runtime-requirements.in`` gets its
dependency snapshot compiled again with uv. Only MAJOR.MINOR.PATCH releases are
considered, and pre-releases only for a plugin that already runs one.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.check_materializer_releases import SemVer
from scripts.check_runtime_environment_freshness import compile_command

# One machine-written sentence per tracked plugin in its verification notes.
EVIDENCE_RE = re.compile(
    r"Live Codex smoke: (?P<package>\S+) (?P<version>\S+), "
    r"(?P<tools>\d+) tools, run (?P<run>\d+)\."
)


class PluginReleaseError(RuntimeError):
    """A plugin release could not be discovered or applied safely."""


@dataclass(frozen=True)
class Pin:
    package: str
    requirement: str  # the package with its extras, without a version
    version: str
    repository: str


@dataclass(frozen=True)
class Update:
    plugin_id: str
    requirement: str
    current: str
    latest: str


def tracked_pins(root: Path = ROOT) -> dict[str, Pin]:
    """Return the pinned upstream release of every opted-in plugin."""
    registry = yaml.safe_load(_registry_path(root).read_text(encoding="utf-8"))
    pins: dict[str, Pin] = {}
    for plugin in registry["plugins"]:
        tracking = plugin.get("release_tracking")
        if not tracking:
            continue
        package = tracking["package"]
        requirements = set()
        for launch in plugin["runtime"]["launch"].values():
            if "url" in launch:
                continue  # a hosted endpoint runs no package
            args = launch.get("args", [])
            if "--from" not in args[:-1]:
                raise PluginReleaseError(f"{plugin['id']}: tracked launches need --from")
            requirements.add(args[args.index("--from") + 1])
        requirement, separator, version = next(iter(requirements), "").partition("==")
        if len(requirements) != 1 or requirement.split("[")[0] != package or not separator:
            raise PluginReleaseError(
                f"{plugin['id']}: launches must share one {package}==VERSION pin, "
                f"found {sorted(requirements)}"
            )
        repository = tracking.get("repository") or plugin["upstream"]["repository"]
        pins[plugin["id"]] = Pin(package, requirement, version, repository)
    return pins


def fetch_pypi(package: str) -> dict[str, Any]:
    request = Request(
        f"https://pypi.org/pypi/{quote(package, safe='')}/json",
        headers={"User-Agent": "Agora-plugin-release-checker"},
    )
    try:
        with urlopen(request, timeout=20) as response:
            return json.load(response)
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        raise PluginReleaseError(f"cannot read PyPI releases of {package}: {exc}") from exc


def parse_version(text: str) -> SemVer:
    """Parse a PyPI version, reading 1.2.0rc1 as the SemVer pre-release 1.2.0-rc.1."""
    return SemVer.parse(re.sub(r"(?<=\d)(a|b|rc)(\d+)$", r"-\1.\2", text))


def latest_release(payload: dict[str, Any], current: SemVer | None = None) -> str:
    """Return the newest stable release.

    A pre-release counts only when ``current`` is one and no newer stable release exists.
    """
    versions: list[tuple[SemVer, str]] = []
    for text, files in payload.get("releases", {}).items():
        try:
            version = parse_version(text)
        except ValueError:
            continue
        if any(not item.get("yanked") for item in files):
            versions.append((version, text))
    stable = [item for item in versions if item[0].prerelease is None]
    if current is None or current.prerelease is None or any(v > current for v, _ in stable):
        versions = stable
    if not versions:
        raise PluginReleaseError("PyPI lists no installable release")
    return max(versions, key=lambda item: item[0])[1]


def find_updates(
    root: Path = ROOT,
    *,
    fetch: Callable[[str], dict[str, Any]] = fetch_pypi,
    plugin_id: str | None = None,
) -> list[Update]:
    pins = tracked_pins(root)
    if plugin_id is not None:
        if plugin_id not in pins:
            raise PluginReleaseError(f"{plugin_id!r} does not track upstream releases")
        pins = {plugin_id: pins[plugin_id]}
    updates = []
    for tracked_id, pin in pins.items():
        current = parse_version(pin.version)
        latest = latest_release(fetch(pin.package), current)
        if parse_version(latest) > current:
            updates.append(Update(tracked_id, pin.requirement, pin.version, latest))
    return updates


def compile_snapshot(root: Path, plugin_id: str) -> None:
    """Resolve a plugin's requirements again, keeping dependencies that still fit."""
    folder = f"plugins/{plugin_id}"
    command = compile_command(
        f"{folder}/runtime-requirements.in", f"{folder}/runtime-constraints.txt"
    )
    result = subprocess.run(command, cwd=root, capture_output=True, text=True)
    if result.returncode != 0:
        raise PluginReleaseError(f"{plugin_id}: uv cannot resolve it: {result.stderr.strip()}")


def apply_update(
    root: Path,
    update: Update,
    *,
    compile_snapshot: Callable[[Path, str], None] = compile_snapshot,
) -> None:
    """Rewrite one plugin's pin, leaving every other registry byte unchanged."""
    old = f"{update.requirement}=={update.current}"
    new = f"{update.requirement}=={update.latest}"
    constraints = root / "plugins" / update.plugin_id / "runtime-constraints.txt"
    requirements = constraints.with_name("runtime-requirements.in")
    before, block, after = _plugin_block(root, update.plugin_id)
    if old not in block:
        raise PluginReleaseError(f"{update.plugin_id}: registry does not pin {old}")

    old_digest = hashlib.sha256(constraints.read_bytes()).hexdigest()
    package = update.requirement.split("[")[0]
    if requirements.exists():
        lines = requirements.read_text(encoding="utf-8").splitlines()
        if lines.count(old) != 1:
            raise PluginReleaseError(f"{update.plugin_id}: {requirements.name} lacks {old}")
        text = "\n".join(new if line == old else line for line in lines)
        original = requirements.read_bytes()
        requirements.write_bytes(f"{text}\n".encode())
        try:
            compile_snapshot(root, update.plugin_id)
        except PluginReleaseError:
            requirements.write_bytes(original)
            raise
        if new not in constraints.read_text(encoding="utf-8").splitlines():
            raise PluginReleaseError(f"{update.plugin_id}: the new snapshot lacks {new}")
    elif constraints.read_text(encoding="utf-8") == f"{old}\n":
        constraints.write_bytes(f"{new}\n".encode())
    elif re.search(rf"^{re.escape(package)}\b(?!-)", constraints.read_text("utf-8"), re.M):
        raise PluginReleaseError(f"{update.plugin_id}: constraint file is not just {old}")
    # Otherwise the file constrains only dependencies, and --from alone pins the package.
    new_digest = hashlib.sha256(constraints.read_bytes()).hexdigest()
    block = re.sub(rf"(?<![\w.-]){re.escape(old)}(?![\w.+-])", new, block)
    _write_registry(root, before + block.replace(old_digest, new_digest) + after)


def evidence(root: Path, plugin_id: str) -> dict[str, str]:
    """Return the version, tool count and run of the last recorded live smoke."""
    matches = list(EVIDENCE_RE.finditer(_plugin_block(root, plugin_id)[1]))
    if len(matches) != 1:
        raise PluginReleaseError(f"{plugin_id}: expected one 'Live Codex smoke' note")
    return matches[0].groupdict()


def record_evidence(root: Path, report: dict[str, Any]) -> None:
    """Replace a plugin's live evidence with a passing CI smoke of its current pin."""
    plugin_id = report.get("plugin")
    pin = tracked_pins(root).get(plugin_id)
    if pin is None:
        raise PluginReleaseError(f"{plugin_id!r} does not track upstream releases")
    run = str((report.get("github") or {}).get("run_id") or "")
    tools = report.get("tool_count")
    if (
        report.get("status") != "ok"
        or report.get("client") != "codex"
        or report.get("startup_only")
    ):
        raise PluginReleaseError(f"{plugin_id}: not a passing live Codex smoke report")
    if f"{pin.requirement}=={pin.version}" not in (report.get("launch") or {}).get("args", []):
        raise PluginReleaseError(f"{plugin_id}: smoke did not launch the pinned release")
    if not run.isdigit() or not isinstance(tools, int) or tools < 1:
        raise PluginReleaseError(f"{plugin_id}: smoke report lacks a CI run or its tools")

    evidence(root, plugin_id)
    before, block, after = _plugin_block(root, plugin_id)
    note = f"Live Codex smoke: {pin.package} {pin.version}, {tools} tools, run {run}."
    _write_registry(root, before + EVIDENCE_RE.sub(note, block) + after)


def pr_body(root: Path, updates: list[Update]) -> str:
    pins = tracked_pins(root)
    lines = ["New upstream releases for plugins that opted in to release tracking.", ""]
    for item in updates:
        repository = f"https://github.com/{pins[item.plugin_id].repository}"
        lines.append(
            f"- **{item.plugin_id}**: `{pins[item.plugin_id].package}` {item.current} → {item.latest} "
            f"([release notes]({repository}/releases/tag/v{item.latest}), "
            f"[changes]({repository}/compare/v{item.current}...v{item.latest}))"
        )
    lines += [
        "",
        "The generated Codex launch of each new release passed one live smoke before this "
        "was proposed; the run is recorded in the plugin's verification notes.",
        "",
        "Merging is enough to deliver the update. No marketplace release is needed. "
        "To skip this version, close this pull request and keep its branch. "
        "The plugin returns with its next release.",
        "",
        "GitHub does not start Foundation for a pull request opened by the Actions token. "
        "Close and reopen this pull request to run it.",
    ]
    return "\n".join(lines) + "\n"


def _registry_path(root: Path) -> Path:
    return Path(root) / "registry/plugins.yaml"


def _write_registry(root: Path, text: str) -> None:
    _registry_path(root).write_bytes(text.encode("utf-8"))


def _plugin_block(root: Path, plugin_id: str) -> tuple[str, str, str]:
    text = _registry_path(root).read_bytes().decode("utf-8")
    match = re.search(rf"^- id: {re.escape(plugin_id)}\n(?:(?!- id: ).*\n?)*", text, re.M)
    if match is None:
        raise PluginReleaseError(f"{plugin_id}: not found in registry/plugins.yaml")
    return text[: match.start()], match.group(), text[match.end() :]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="print tracked plugin IDs as JSON")
    parser.add_argument("--plugin", metavar="ID", help="check only this plugin")
    parser.add_argument("--apply", action="store_true", help="write the newer pins")
    parser.add_argument("--pr-body", type=Path, help="write a pull request description")
    parser.add_argument(
        "--record-evidence", type=Path, metavar="REPORT", help="record a passing smoke report"
    )
    args = parser.parse_args()
    try:
        if args.list:
            print(json.dumps(list(tracked_pins(ROOT))))
            return 0
        if args.record_evidence:
            report = json.loads(args.record_evidence.read_text(encoding="utf-8"))
            record_evidence(ROOT, report)
            return 0
        updates = find_updates(ROOT, plugin_id=args.plugin)
        if args.apply:
            for update in updates:
                apply_update(ROOT, update)
        if args.pr_body and updates:
            args.pr_body.write_text(pr_body(ROOT, updates), encoding="utf-8")
    except (PluginReleaseError, OSError, ValueError) as exc:
        print(f"Plugin release check failed: {exc}", file=sys.stderr)
        return 1
    for item in updates:
        print(f"{item.requirement} {item.current} -> {item.latest}", file=sys.stderr)
    # stdout names each plugin and its new version, for the workflow.
    for item in updates:
        print(item.plugin_id, item.latest)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
