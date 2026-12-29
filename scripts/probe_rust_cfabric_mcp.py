#!/usr/bin/env python3
"""Opt-in upstream Rust MCP compatibility evidence, not an Agora runtime migration."""
from __future__ import annotations

import asyncio
import csv
import json
import re
import shutil
import subprocess
import hashlib
import sys
import tempfile
import threading
import time
from datetime import timedelta
from importlib.metadata import version
from pathlib import Path

from scripts.context_fabric_mcp_result import decode_mcp_result


def native_word_ids(path: Path) -> set[int]:
    """Independent oracle for the pinned CUC's explicitly ranged otype feature."""
    end = 0
    words: set[int] = set()
    data = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if not data:
            if not line:
                data = True
            continue
        if not line:
            continue
        match = re.fullmatch(r"([0-9]+)(?:-([0-9]+))?\t(\S+)", line)
        if match is None:
            raise ValueError(f"Unexpected explicit otype range: {line!r}")
        start = int(match[1])
        stop = int(match[2] or match[1])
        if start != end + 1 or stop < start:
            raise ValueError("Noncontiguous or invalid otype range")
        if match[3] == "word":
            words.update(range(start, stop + 1))
        end = stop
    if not words:
        raise ValueError("Pinned native source has no word ranges")
    return words


def native_word_count(path: Path) -> int:
    return len(native_word_ids(path))


def require_exact_count(payload: object, expected: int) -> None:
    if (
        not isinstance(payload, dict)
        or "error" in payload
        or type(payload.get("total_count")) is not int
        or payload["total_count"] != expected
    ):
        raise ValueError(f"Expected exact native word count {expected}; received {payload!r}")


def require_full_statistics(payload: dict, expected: int) -> None:
    require_exact_count(payload, expected)
    nodes = payload.get("nodes")
    if not isinstance(nodes, dict) or set(nodes) != {"0_word"}:
        raise ValueError("Statistics lacks exactly one word atom")
    atom = nodes["0_word"]
    if (
        not isinstance(atom, dict)
        or atom.get("type") != "word"
        or type(atom.get("count")) is not int
        or atom["count"] != expected
        or atom.get("distributions") != {"otype": [{"value": "word", "count": expected}]}
    ):
        raise ValueError("Statistics did not include every native word")


def verify_csv_export(path: Path, payload: dict, expected_ids: set[int]) -> int:
    require_exact_count(payload, len(expected_ids))
    if (
        payload.get("file_path") != str(path)
        or type(payload.get("rows_written")) is not int
        or payload["rows_written"] != len(expected_ids)
    ):
        raise ValueError("Incorrect CSV export receipt")
    seen: set[int] = set()
    with path.open(encoding="utf-8", newline="") as stream:
        rows = csv.DictReader(stream)
        if rows.fieldnames != ["node0_node", "node0_otype", "node0_text", "node0_section_ref"]:
            raise ValueError("Unexpected CSV header")
        for row in rows:
            if None in row or any(value is None for value in row.values()):
                raise ValueError("Malformed CSV row")
            node = int(row["node0_node"])
            if node in seen or node not in expected_ids or row["node0_otype"] != "word":
                raise ValueError("CSV contains duplicate or unexpected native word node")
            seen.add(node)
    if seen != expected_ids:
        raise ValueError("CSV is missing native word nodes")
    return len(seen)


async def probe(corpus: Path, expected_ids: set[int]) -> dict:
    expected = len(expected_ids)
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=str(Path(sys.executable).with_name("cfabric-mcp")),
        args=["--corpus", str(corpus)],
    )
    started = time.monotonic()
    async with stdio_client(params) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            initialized = time.monotonic() - started

            async def search(return_type: str, **kwargs):
                response = await session.call_tool(
                    "search", {"template": "word", "return_type": return_type, **kwargs},
                    read_timeout_seconds=timedelta(seconds=180),
                )
                return decode_mcp_result(response, tool_name="search")

            first = await search("count")
            require_exact_count(first, expected)
            cached = await search("count")
            require_exact_count(cached, expected)
            page = await search("results", limit=3)
            require_exact_count(page, expected)
            if (
                page.get("results_truncated") is not True
                or page.get("cached_count") != 10000
                or not isinstance(page.get("results"), list)
                or len(page["results"]) != 3
            ):
                raise ValueError("Incorrect bounded result-cache metadata")
            # The cache is already capped at 10,000. Statistics and CSV must
            # use the complete matches, not merely the cached prefix.
            statistics = await search("statistics", aggregate_features=["otype"])
            require_full_statistics(statistics, expected)
            with tempfile.TemporaryDirectory(prefix="rust-cuc-csv-") as temp:
                path = Path(temp).resolve() / "words.csv"
                response = await session.call_tool(
                    "search_csv",
                    {"template": "word", "file_path": str(path), "limit": expected},
                    read_timeout_seconds=timedelta(seconds=180),
                )
                receipt = decode_mcp_result(response, tool_name="search_csv")
                exported = verify_csv_export(path, receipt, expected_ids)
            return {
                "statistics_count": statistics["total_count"],
                "statistics_word_distribution": expected,
                "csv_verified_native_ids": exported,
                "startup_seconds": round(initialized, 6),
                "first_count": first["total_count"],
                "cached_count_query": cached["total_count"],
                "page_cache_count": page["cached_count"],
                "page_truncated": page["results_truncated"],
            }


def probe_explicit_compile(corpus: Path, expected_ids: set[int]) -> dict:
    """Exercise Agora's bounded worker and public explicit open on real native data."""
    from agora_context_fabric.cold_compile import ColdCompileSupervisor
    from cfabric import Fabric

    with tempfile.TemporaryDirectory(prefix="agora-opaque-compile-") as temp:
        root = Path(temp)
        source = root / "native"
        shutil.copytree(corpus, source, ignore=shutil.ignore_patterns(".cf*", ".tf"))
        stage = root / "staging"
        stage.mkdir()
        artifact = stage / "opaque"
        before = {p.name: (p.stat().st_size, p.stat().st_mtime_ns) for p in source.iterdir()}
        result = ColdCompileSupervisor().run(
            path=source, logical_name="explicit-cuc", features=None,
            artifact_path=artifact, compile_budget_bytes=512 * 1024**2,
            timeout_seconds=120, min_free_bytes=0, cancel_event=threading.Event(),
        )
        stamp = artifact.stat().st_mtime_ns
        api = Fabric(locations=str(source), silent="deep").openMapped(str(artifact))
        if set(api.F.otype.s("word")) != expected_ids:
            raise ValueError("Explicit open does not preserve native word nodes")
        if artifact.stat().st_mtime_ns != stamp:
            raise ValueError("Explicit open changed compiled artifact")
        after = {p.name: (p.stat().st_size, p.stat().st_mtime_ns) for p in source.iterdir()}
        if before != after:
            raise ValueError("Explicit compile/open altered native source directory")
        del api
        # A separate interpreter must reopen the opaque artifact without
        # compiling or modifying either the native source or the artifact.
        # Compare actual node identities rather than only cardinality.
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
        expected_digest = hashlib.sha256(
            ",".join(map(str, sorted(expected_ids))).encode("ascii")
        ).hexdigest()
        subprocess.run(
            [sys.executable, "-c", """
import hashlib, sys
from cfabric import Fabric
source, artifact, expected = sys.argv[1:]
api = Fabric(locations=source, silent="deep").openMapped(artifact)
actual = hashlib.sha256(
    ",".join(map(str, sorted(api.F.otype.s("word")))).encode("ascii")
).hexdigest()
if actual != expected:
    raise RuntimeError("Fresh explicit open changed native word identities")
""", str(source), str(artifact), expected_digest],
            check=True, timeout=60,
        )
        if (artifact.stat().st_mtime_ns != stamp
                or hashlib.sha256(artifact.read_bytes()).hexdigest() != digest):
            raise ValueError("Fresh explicit open rewrote the artifact")
        if before != {p.name: (p.stat().st_size, p.stat().st_mtime_ns)
                      for p in source.iterdir()}:
            raise ValueError("Fresh explicit open changed native sources")
        return {
            "fresh_process_reopen_verified": True,
            "artifact_sha256": digest,
            "verified_word_nodes": len(expected_ids),
            "observed_compiled_bytes": result.observed_compiled_bytes,
            "artifact_bytes": artifact.stat().st_size,
            "elapsed_seconds": result.elapsed_seconds,
            "source_unchanged": True,
        }


def probe_managed_artifact(corpus: Path, expected_ids: set[int]) -> dict:
    """Exercise existing cache lease, publication, warm reuse and eviction."""
    from agora_context_fabric.compiled_artifact import ensure_compiled_artifact
    from agora_context_fabric.cold_compile import ColdCompileSupervisor
    from agora_context_fabric.gitstore import GitStore
    from agora_context_fabric.resolver import PreparedCorpus
    from cfabric import Fabric

    with tempfile.TemporaryDirectory(prefix="agora-managed-compiled-") as tmp:
        store = GitStore(Path(tmp), min_free_bytes=0)
        revision = "0408967b1808c1f22c69e299d302b1e7b5e26354"
        source = store.snapshots_dir / "cuc" / revision / "corpora" / "tf" / "0.2.8"
        source.parent.mkdir(parents=True)
        shutil.copytree(corpus, source, ignore=shutil.ignore_patterns(".cf*", ".tf"))
        prepared = PreparedCorpus("cuc", None, "cuc@0.2.8", "tf/0.2.8",
                                  source, "0.2.8", revision)

        def compile_artifact(path):
            ColdCompileSupervisor().run(
                path=source, logical_name=prepared.logical_name, features=None,
                artifact_path=path, compile_budget_bytes=512 * 1024**2,
                timeout_seconds=120, min_free_bytes=store.min_free_bytes,
                cancel_event=threading.Event(),
            )

        def validate_artifact(path):
            api = Fabric(locations=str(source), silent="deep").openMapped(str(path))
            if set(api.F.otype.s("word")) != expected_ids:
                raise ValueError("Managed explicit artifact changed native node IDs")
            del api

        def no_compile(_path):
            raise AssertionError("Warm managed artifact tried to compile again")

        with store.acquire_cache_lease(source) as lease:
            options = dict(lease=lease, engine_version=version("context-fabric"),
                           validate_artifact=validate_artifact)
            artifact = ensure_compiled_artifact(
                store, prepared, compile_artifact=compile_artifact, **options
            )
            size = artifact.stat().st_size
            if store.remove_cache_object(source)["skipped_in_use"] != 1:
                raise ValueError("Leased compiled artifact was not protected")
        # A new store instance simulates reopening the persisted cache.
        store = GitStore(Path(tmp), min_free_bytes=0)
        with store.acquire_cache_lease(source) as lease:
            options["lease"] = lease
            reused = ensure_compiled_artifact(
                store, prepared, compile_artifact=no_compile, **options
            )
            if reused != artifact or reused.stat().st_size != size:
                raise ValueError("Managed artifact reuse changed output")
            if store.cache_status()["indexed_cache_bytes"] < size:
                raise ValueError("Managed artifact missing from cache accounting")
        if store.remove_cache_object(source)["removed_entries"] != 1 or artifact.exists():
            raise ValueError("Managed artifact was not evicted with its source")
        return {"artifact_bytes": size, "native_words": len(expected_ids),
                "warm_reuse": True, "lease_protected": True, "evicted": True}


def main() -> None:
    corpus = Path(sys.argv[1]).resolve()
    report = {
        "engine_version": version("context-fabric"),
        "mcp_version": version("cfabric-mcp"),
        "corpus_commit": "0408967b1808c1f22c69e299d302b1e7b5e26354",
        "runs": [],
    }
    output = Path("rust-mcp-cuc-probe.json")
    try:
        if (report["engine_version"], report["mcp_version"]) != ("0.6.0", "0.2.0rc1"):
            raise ValueError("Unexpected candidate package versions")
        expected_ids = native_word_ids(corpus / "otype.tf")
        expected = len(expected_ids)
        if expected != 27770:
            raise ValueError(f"Unexpected pinned CUC word count: {expected}")
        report["native_count"] = expected
        if (corpus / ".cfr").exists() or (corpus / ".cfm").exists():
            raise ValueError("Expected a fresh native corpus, not an existing cache")
        for attempt in ("first_process", "second_process"):
            result = asyncio.run(probe(corpus, expected_ids))
            result["process"] = attempt
            compiled = corpus / ".cfr"
            result["cfr_files"] = sum(p.is_file() for p in compiled.rglob("*"))
            result["cfr_bytes"] = sum(p.stat().st_size for p in compiled.rglob("*") if p.is_file())
            report["runs"].append(result)
            if not result["cfr_files"]:
                raise ValueError("No Rust compiled cache was observed")
        if "--explicit-compile" in sys.argv[2:]:
            report["explicit_compile"] = probe_explicit_compile(corpus, expected_ids)
            report["managed_artifact"] = probe_managed_artifact(corpus, expected_ids)
    except Exception as exc:
        report["error"] = repr(exc)
        raise
    finally:
        output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
