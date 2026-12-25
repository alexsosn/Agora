#!/usr/bin/env python3
"""Move opted-in plugins to newer PyPI releases of their upstream package.

A plugin opts in with ``release_tracking: {mode: pypi, package: NAME}`` in
``registry/plugins.yaml``. Only plugins whose constraint file is that single pin
are supported; compiled dependency snapshots need a reviewed re-resolution.
Only MAJOR.MINOR.PATCH releases are considered.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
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
    version: str
    repository: str


@dataclass(frozen=True)
class Update:
    plugin_id: str
    package: str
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
            args = launch.get("args", [])
            if "--from" not in args[:-1]:
                raise PluginReleaseError(f"{plugin['id']}: tracked launches need --from")
            requirements.add(args[args.index("--from") + 1])
        name, separator, version = next(iter(requirements)).partition("==")
        if len(requirements) != 1 or name != package or not separator:
            raise PluginReleaseError(
                f"{plugin['id']}: launches must share one {package}==VERSION pin, "
                f"found {sorted(requirements)}"
            )
        pins[plugin["id"]] = Pin(package, version, plugin["upstream"]["repository"])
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


def latest_stable(payload: dict[str, Any]) -> SemVer:
    versions = []
    for text, files in payload.get("releases", {}).items():
        try:
            version = SemVer.parse(text)
        except ValueError:
            continue
        if version.prerelease is None and any(not item.get("yanked") for item in files):
            versions.append(version)
    if not versions:
        raise PluginReleaseError("PyPI lists no installable stable release")
    return max(versions)


def find_updates(
    root: Path = ROOT, *, fetch: Callable[[str], dict[str, Any]] = fetch_pypi
) -> list[Update]:
    updates = []
    for plugin_id, pin in tracked_pins(root).items():
        latest = latest_stable(fetch(pin.package))
        if latest > SemVer.parse(pin.version):
            updates.append(Update(plugin_id, pin.package, pin.version, str(latest)))
    return updates


def apply_update(root: Path, update: Update) -> None:
    """Rewrite one plugin's pin, leaving every other registry byte unchanged."""
    old, new = f"{update.package}=={update.current}", f"{update.package}=={update.latest}"
    constraints = root / "plugins" / update.plugin_id / "runtime-constraints.txt"
    if constraints.read_text(encoding="utf-8") != f"{old}\n":
        raise PluginReleaseError(f"{update.plugin_id}: constraint file is not just {old}")
    before, block, after = _plugin_block(root, update.plugin_id)
    if old not in block:
        raise PluginReleaseError(f"{update.plugin_id}: registry does not pin {old}")

    old_digest = hashlib.sha256(constraints.read_bytes()).hexdigest()
    constraints.write_bytes(f"{new}\n".encode())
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
    if f"{pin.package}=={pin.version}" not in (report.get("launch") or {}).get("args", []):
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
            f"- **{item.plugin_id}**: `{item.package}` {item.current} → {item.latest} "
            f"([release notes]({repository}/releases/tag/v{item.latest}), "
            f"[changes]({repository}/compare/v{item.current}...v{item.latest}))"
        )
    lines += [
        "",
        "The generated Codex launch of each new release passed one live smoke before this "
        "was proposed; the run is recorded in the plugin's verification notes.",
        "",
        "Merging is enough to deliver the update. No marketplace release is needed. "
        "To skip these versions, close this pull request and keep its branch. "
        "They return only together with a newer release.",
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
    parser.add_argument("--apply", action="store_true", help="write the newer pins")
    parser.add_argument("--pr-body", type=Path, help="write a pull request description")
    parser.add_argument(
        "--record-evidence", type=Path, metavar="REPORT", help="record a passing smoke report"
    )
    args = parser.parse_args()
    try:
        if args.record_evidence:
            report = json.loads(args.record_evidence.read_text(encoding="utf-8"))
            record_evidence(ROOT, report)
            return 0
        updates = find_updates(ROOT)
        if args.apply:
            for update in updates:
                apply_update(ROOT, update)
        if args.pr_body and updates:
            args.pr_body.write_text(pr_body(ROOT, updates), encoding="utf-8")
    except (PluginReleaseError, OSError, ValueError) as exc:
        print(f"Plugin release check failed: {exc}", file=sys.stderr)
        return 1
    for item in updates:
        print(f"{item.package} {item.current} -> {item.latest}", file=sys.stderr)
    # stdout carries only the plugin IDs, for the workflow.
    print(" ".join(item.plugin_id for item in updates))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
