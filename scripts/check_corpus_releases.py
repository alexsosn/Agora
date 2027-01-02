#!/usr/bin/env python3
"""Move pinned Context-Fabric corpora to newer upstream data.

Most corpora follow their upstream default branch and need no update. A pinned
corpus opts in with ``release_tracking`` in ``registry/resources.yaml``:

- ``{mode: github-releases, tag: "v{version}"}`` follows stable GitHub releases.
  ``*`` in the tag stands for digits and dots. Archive corpora also name their
  ``asset``.
- ``{mode: default-branch}`` follows new Text-Fabric data on the default branch.

Upstream code is never run. Archives are only checked and read for the dataset
version. Collection indexes are generated again from Git metadata.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import zipfile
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

from scripts.check_materializer_releases import (
    GitHubApi,
    ReleaseDiscoveryError,
    SemVer,
    resolve_tag_commit,
)

MAX_ARCHIVE_BYTES = 536_870_912  # the limit in registry/schema/resources.schema.json
MAX_COMPARED_FILES = 300  # GitHub lists no more files than this in a comparison
VERSION_LINE = re.compile(r"^@version=(\S+)$", re.M)


@dataclass(frozen=True)
class Update:
    corpus_id: str
    before: str
    after: str
    url: str
    # Names the proposal. Unlike ``after``, it stays the same while only commits
    # without new data arrive.
    version: str
    # (YAML key, old value, new value) inside this corpus's registry entry.
    changes: tuple[tuple[str, str, str], ...] = ()
    index_revision: str | None = None


class CorpusApi(GitHubApi):
    """GitHub reads that corpora need on top of release and tag lookups."""

    def directories(self, repository: str, path: str, ref: str | None) -> list[str]:
        query = f"?ref={quote(ref, safe='')}" if ref else ""
        payload = self._json(
            f"{self.api_base}/repos/{self._repository_path(repository)}/contents/{path}{query}"
        )
        if not isinstance(payload, list):
            raise ReleaseDiscoveryError(f"{repository}: {path} is not a directory")
        return [item["name"] for item in payload if item.get("type") == "dir"]

    def changed_files(self, repository: str, base: str) -> tuple[str, dict[str, str]]:
        """Return the default-branch commit, and the files changed since ``base`` by blob."""
        root = f"{self.api_base}/repos/{self._repository_path(repository)}"
        head = self._json(f"{root}/commits/HEAD")["sha"]
        if head == base:
            return head, {}
        comparison = self._json(f"{root}/compare/{base}...{head}")
        if comparison["status"] != "ahead":
            raise ReleaseDiscoveryError(f"{repository}: the default branch left {base}")
        return head, {item["filename"]: str(item["sha"]) for item in comparison["files"]}


def fetch_archive(url: str, size: int) -> bytes:
    request = Request(url, headers={"User-Agent": "Agora-corpus-release-checker"})
    try:
        with urlopen(request, timeout=60) as response:
            return response.read(size + 1)
    except (URLError, TimeoutError, OSError) as exc:
        raise ReleaseDiscoveryError(f"cannot download {url}: {exc}") from exc


def dataset_version(archive: bytes) -> str:
    """Read the Text-Fabric version from the dataset's own node type feature."""
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        names = [name for name in bundle.namelist() if Path(name).name == "otype.tf"]
        if len(names) != 1:
            raise ReleaseDiscoveryError(f"expected one otype.tf in the archive, found {names}")
        with bundle.open(names[0]) as member:
            match = VERSION_LINE.search(member.read(65_536).decode("utf-8", errors="replace"))
    if match is None:
        raise ReleaseDiscoveryError("the archived dataset states no @version")
    return match.group(1)


def tag_version(pattern: str, tag: str) -> SemVer | None:
    expression = re.escape(pattern).replace(r"\*", r"[\d.]+")
    match = re.fullmatch(expression.replace(r"\{version\}", r"(?P<version>[\d.]+)"), tag)
    try:
        return SemVer.parse(match["version"]) if match else None
    except ValueError:
        return None


def _asset_name(resource: dict[str, Any], version: SemVer) -> str:
    return resource["release_tracking"]["asset"].format(
        version=version, major=version.major, minor=version.minor
    )


def _newest_release(
    resource: dict[str, Any], api: Any, current: SemVer
) -> tuple[SemVer, dict[str, Any]] | None:
    """Return the newest usable release after ``current``."""
    found = []
    for release in api.list_releases(resource["upstream"]["repository"]):
        version = tag_version(resource["release_tracking"]["tag"], release["tag_name"])
        if version is None or version <= current or release["draft"] or release["prerelease"]:
            continue
        if "asset" in resource["release_tracking"]:
            name = _asset_name(resource, version)
            if name not in {item["name"] for item in release["assets"]}:
                # The upstream may release other corpora, or may have renamed the asset.
                print(
                    f"::warning::{resource['id']}: {release['tag_name']} has no asset {name}",
                    file=sys.stderr,
                )
                continue
        found.append((version, release))
    if not found:
        return None
    newest = max(found, key=lambda item: item[0])
    if sum(version == newest[0] for version, _ in found) != 1:
        raise ReleaseDiscoveryError(f"several releases have version {newest[0]}")
    return newest


def _archive_update(
    resource: dict[str, Any], version: SemVer, release: dict[str, Any], commit: str,
    fetch: Callable[[str, int], bytes],
) -> tuple[tuple[str, str, str], ...]:
    name = _asset_name(resource, version)
    asset = next(item for item in release["assets"] if item["name"] == name)
    size = asset["size"]
    algorithm, _, digest = str(asset.get("digest")).partition(":")
    if algorithm != "sha256" or not 0 < size <= MAX_ARCHIVE_BYTES:
        raise ReleaseDiscoveryError(f"{asset['name']} has no SHA-256 digest or is too large")
    archive = fetch(asset["browser_download_url"], size)
    if len(archive) != size or hashlib.sha256(archive).hexdigest() != digest:
        raise ReleaseDiscoveryError(f"{asset['name']} does not match its published digest")
    old = resource["acquisition"]["archive"]
    # Some datasets state no version of their own, or an unrelated one. An entry
    # that is named after its release stays named after its release.
    pinned = tag_version(resource["release_tracking"]["tag"], old["release_tag"])
    follows_release = str(old["version"]) == str(pinned)
    new = {
        "release_tag": release["tag_name"],
        "asset_name": asset["name"],
        "sha256": digest,
        "compressed_bytes": size,
        "version": str(version) if follows_release else dataset_version(archive),
    }
    return (
        ("ref", resource["upstream"]["ref"], commit),
        *((key, str(old[key]), str(value)) for key, value in new.items()),
    )


def _release_update(
    resource: dict[str, Any], api: Any, fetch: Callable[[str, int], bytes]
) -> Update | None:
    upstream = resource["upstream"]
    archive = resource["acquisition"].get("archive")
    tracking = resource["release_tracking"]
    # One release can pin several dataset roots without selecting any of them.
    tag = archive["release_tag"] if archive else tracking.get("current_tag")
    if tag:
        current = tag_version(tracking["tag"], tag)
        if current is None:
            raise ReleaseDiscoveryError("the pinned release does not match the tracked tag")
    else:
        current = SemVer.parse(upstream["tf_path"].rpartition("/")[2])
    newest = _newest_release(resource, api, current)
    if newest is None:
        return None
    version, release = newest
    commit = resolve_tag_commit(api, upstream["repository"], release["tag_name"])
    if archive:
        changes = _archive_update(resource, version, release, commit, fetch)
    elif tag:
        changes = (("ref", upstream["ref"], commit), ("current_tag", tag, release["tag_name"]))
    else:
        folder = upstream["tf_path"].rpartition("/")[0]
        # Without a pinned commit, users read the default branch.
        ref = commit if "ref" in upstream else None
        if str(version) not in api.directories(upstream["repository"], folder, ref):
            raise ReleaseDiscoveryError(f"{release['tag_name']} has no {folder}/{version}")
        changes = (("tf_path", upstream["tf_path"], f"{folder}/{version}"),)
        if ref:
            changes = (("ref", upstream["ref"], ref), *changes)
    return Update(
        resource["id"], str(current), str(version), release["html_url"], str(version), changes
    )


def _branch_update(resource: dict[str, Any], api: Any, root: Path) -> Update | None:
    upstream = resource["upstream"]
    index = (resource.get("collection") or {}).get("member_index")
    if index:
        text = (root / index).read_text(encoding="utf-8")
        pinned = re.search(r"^source_revision: ([0-9a-f]{40})$", text, re.M)
        if pinned is None:
            raise ReleaseDiscoveryError(f"{index} names no source revision")
        base, folder, prefix = pinned.group(1), "", ""
    else:
        base, folder = upstream["ref"], upstream["tf_path"].rpartition("/")[0]
        prefix = f"{folder}/"
    head, files = api.changed_files(upstream["repository"], base)
    data = sorted(
        item for item in files.items() if item[0].endswith(".tf") and item[0].startswith(prefix)
    )
    truncated = len(files) >= MAX_COMPARED_FILES
    if not data and not truncated:
        return None
    url = f"https://github.com/{upstream['repository']}/compare/{base}...{head}"
    # A truncated list may miss data, so there only the commit names the state.
    version = head[:12] if truncated else (
        "data-" + hashlib.sha256(repr(data).encode()).hexdigest()[:8]
    )
    if index:
        return Update(resource["id"], base[:12], head[:12], url, version, index_revision=head)
    # Other editions in the same folder are not newer versions of this one.
    edition = re.match(r"(?:.*[^\d.])?", upstream["tf_path"].rpartition("/")[2]).group()
    versions = []
    for name in api.directories(upstream["repository"], folder, head):
        match = re.fullmatch(re.escape(edition) + r"(\d+(?:\.\d+)*)", name)
        if match:
            versions.append((tuple(map(int, match[1].split("."))), name))
    if not versions:
        raise ReleaseDiscoveryError(f"no dataset version under {folder}")
    path = f"{folder}/{max(versions)[1]}"
    changes = (("ref", base, head), ("tf_path", upstream["tf_path"], path))
    return Update(resource["id"], base[:12], head[:12], url, version, changes)


def tracked(root: Path = ROOT) -> dict[str, dict[str, Any]]:
    document = yaml.safe_load(_registry_path(root).read_text(encoding="utf-8"))
    return {item["id"]: item for item in document["resources"] if "release_tracking" in item}


def find_update(
    corpus_id: str,
    api: Any,
    root: Path = ROOT,
    *,
    fetch: Callable[[str, int], bytes] = fetch_archive,
) -> Update | None:
    corpora = tracked(root)
    if corpus_id not in corpora:
        raise ReleaseDiscoveryError(f"{corpus_id!r} does not track upstream data")
    resource = corpora[corpus_id]
    if resource["release_tracking"]["mode"] == "default-branch":
        return _branch_update(resource, api, root)
    return _release_update(resource, api, fetch)


def generate_index(root: Path, corpus_id: str) -> None:
    script = "scripts/generate_context_fabric_collection_indexes.py"
    subprocess.run([sys.executable, script, "--resource", corpus_id], cwd=root, check=True)


def apply_update(
    root: Path, update: Update, *, generate: Callable[[Path, str], None] = generate_index
) -> None:
    """Write the new pin. Everything else about the corpus stays for review."""
    if update.index_revision:
        index = root / tracked(root)[update.corpus_id]["collection"]["member_index"]
        document = yaml.safe_load(index.read_text(encoding="utf-8"))
        # The generator keeps the trust of members already listed at its revision. Nobody
        # has checked any member at the new one.
        document |= {"source_revision": update.index_revision, "members": []}
        index.write_bytes(yaml.safe_dump(document, sort_keys=False).encode("utf-8"))
        generate(root, update.corpus_id)
        return
    path = _registry_path(root)
    text = path.read_bytes().decode("utf-8")
    entry = re.search(rf"^- id: {re.escape(update.corpus_id)}\n(?:(?!- id: ).*\n?)*", text, re.M)
    if entry is None:
        raise ReleaseDiscoveryError(f"{update.corpus_id}: not found in the registry")
    block = entry.group()
    for key, old, new in update.changes:
        # Quotes keep a version such as '1.1' a string.
        pattern = rf"(?<![\w-])({key}: )(['\"]?){re.escape(old)}\2(?=[,}}\s])"
        quoted = "'" if key == "version" and not isinstance(yaml.safe_load(new), str) else ""
        block, count = re.subn(
            pattern, lambda m: f"{m[1]}{m[2] or quoted}{new}{m[2] or quoted}", block
        )
        if count != 1:
            raise ReleaseDiscoveryError(f"{update.corpus_id}: {key} is not {old} exactly once")
    path.write_bytes((text[: entry.start()] + block + text[entry.end() :]).encode("utf-8"))


def pr_body(update: Update) -> str:
    collection = ""
    if update.index_revision:
        collection = """
- Members that Agora had verified are back to `community`, because nobody has checked them at the new revision. Restore their status in the member index only after their checks pass."""
    return f"""Newer upstream data for the pinned corpus **{update.corpus_id}**: {update.before} → {update.after} ([upstream]({update.url})).

Only the pin and the files generated from it changed. No upstream code was run, and the corpus was not loaded here.

Before merging:

- Close and reopen this pull request to start CI, which GitHub does not do for the Actions token. The corpus checks load the new data where Agora has a check for this corpus. A failed node or verse count can mean that the data really changed; then review the counts.
- Check that the licence, the description and the notes in `registry/resources.yaml` still hold. They keep the date and version at which they were checked.{collection}

To skip this version, close this pull request and keep its branch. The corpus returns with its next version.
"""


def _registry_path(root: Path) -> Path:
    return Path(root) / "registry/resources.yaml"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="print tracked corpus IDs as JSON")
    parser.add_argument("--corpus", metavar="ID", action="append", help="check only this corpus")
    parser.add_argument("--apply", action="store_true", help="write the newer pins")
    parser.add_argument("--pr-body", type=Path, help="write a pull request description")
    args = parser.parse_args()
    if args.list:
        print(json.dumps(list(tracked())))
        return 0
    api = CorpusApi(token=os.environ.get("GITHUB_TOKEN"))
    failed = False
    for corpus_id in args.corpus or tracked():
        try:
            update = find_update(corpus_id, api)
            if update is None:
                continue
            if args.apply:
                apply_update(ROOT, update)
            if args.pr_body:
                args.pr_body.write_text(pr_body(update), encoding="utf-8")
        except (
            ReleaseDiscoveryError, OSError, KeyError, ValueError,
            subprocess.CalledProcessError, zipfile.BadZipFile,
        ) as exc:
            print(f"{corpus_id}: update check failed: {exc!r}", file=sys.stderr)
            failed = True
            continue
        print(f"{corpus_id} {update.before} -> {update.after}", file=sys.stderr)
        # stdout names each corpus and the proposed version, for the workflow.
        print(corpus_id, update.version)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
