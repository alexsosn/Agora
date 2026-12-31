"""Live #237: registered Burns with real original source and immutable CUC.

Only the CI runner downloads Burns' licensed Workbooks and caches generated
local artifacts. Neither source PDFs, generated CSV, nor TF are redistributed.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import sys
from datetime import timedelta
from pathlib import Path

import yaml
from tf.fabric import Fabric

from scripts.agora_compose_feature_module import (
    _bundled_context_fabric_resolver,
    main as module_cli,
)
from scripts.context_fabric_mcp_result import decode_mcp_result

CUC_COMMIT = "0408967b1808c1f22c69e299d302b1e7b5e26354"
_DEFAULT_CUC = next(
    item for item in yaml.safe_load(
        (Path(__file__).resolve().parents[1] / "registry/resources.yaml").read_text("utf-8")
    )["resources"] if item["id"] == "cuc"
)["upstream"]
DEFAULT_CUC_COMMIT = _DEFAULT_CUC["ref"]
DEFAULT_CUC_VERSION = _DEFAULT_CUC["tf_path"].rpartition("/")[2]
# DT-UCPH/cuc d267e2c1, tf/0.5.0/otype.tf. The Burns parent remains 0.2.8.
DEFAULT_COUNTS = {"sign": 298016, "word": 61880, "tablet": 1284}
WARP = ("otype.tf", "oslots.tf", "otext.tf")


def _hash_warp(root: Path) -> dict[str, str]:
    return {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
            for name in WARP}


async def verify_context_fabric_mcp(
    cache: Path, *, expected_slots: int, expected_carriers: int,
) -> None:
    """Exercise the supported public MCP consumer with the real local module.

    Preparation/load must reuse the same immutable CUC cache and the published
    Burns module; it must not download or install third-party code.
    """
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    root = Path(__file__).resolve().parents[1]
    env = dict(
        os.environ,
        PYTHONPATH=str(root / "plugins/context-fabric/src"),
        AGORA_CORPUS_MIN_FREE_GB="0",
    )
    params = StdioServerParameters(
        command=sys.executable,
        args=[
            "-m", "agora_context_fabric.server",
            "--plugin-root", str(root / "plugins/context-fabric"),
            "--cache-dir", str(cache),
        ],
        env=env,
    )
    async with stdio_client(params) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()

            async def call(tool_name: str, **arguments):
                response = await session.call_tool(
                    tool_name, arguments,
                    read_timeout_seconds=(
                        timedelta(minutes=15) if tool_name == "load_corpus"
                        else timedelta(minutes=5)
                    ),
                )
                return decode_mcp_result(response, tool_name=tool_name)

            default = await call("prepare_corpus", resource_id="cuc", source_mode="offline")
            assert default["source_revision"] == DEFAULT_CUC_COMMIT, default
            assert default["version"] == DEFAULT_CUC_VERSION, default
            prepared = await call(
                "prepare_corpus", resource_id="cuc", version="0.2.8",
                source_mode="offline", modules=["cuc-burns"],
            )
            if prepared.get("source_revision") != CUC_COMMIT:
                raise AssertionError(
                    f"MCP prepared a different parent: {prepared.get('source_revision')}"
                )
            loaded = await call(
                "load_corpus", resource_id="cuc", version="0.2.8",
                source_mode="offline", modules=["cuc-burns"],
                features=["burns_headword_1"],
                max_compile_minutes=12,
            )
            logical_name = loaded["logical_name"]
            assert "cuc-burns" in logical_name, logical_name
            try:
                description = await call(
                    "describe_corpus", corpus=logical_name,
                )
                assert description, "MCP did not describe loaded CUC+Burns"
                count = await call(
                    "search", corpus=logical_name,
                    template="word burns_headword_1",
                    return_type="count",
                )
                # Real cfabric_mcp search(return_type="count") returns
                # {"total_count": N, "template": query}, not {"count": N}.
                assert isinstance(count, dict), count
                result_count = count.get("total_count")
                assert isinstance(result_count, int) and not isinstance(result_count, bool), count
                assert result_count == expected_carriers and result_count > 0, (
                    "MCP Burns hit count differs from native TF carrier count",
                    count, expected_carriers,
                )
                print(json.dumps({
                    "stage": "context-fabric-mcp",
                    "prepared_revision": prepared["source_revision"],
                    "logical_name": logical_name,
                    "burns_query_count": int(result_count),
                    "native_carriers": expected_carriers,
                    "native_slots": expected_slots,
                    "loaded": True,
                }, sort_keys=True), flush=True)
            finally:
                unloaded = await call(
                    "unload_corpus", logical_name=logical_name,
                )
                assert unloaded.get("was_loaded"), unloaded

            # The scoped old overlay must not move the ordinary cached default.
            default = await call("prepare_corpus", resource_id="cuc", source_mode="offline")
            assert default["source_revision"] == DEFAULT_CUC_COMMIT, default
            assert default["version"] == DEFAULT_CUC_VERSION, default
            loaded = await call("load_corpus", resource_id="cuc", source_mode="offline",
                                features=["sign", "usign"], max_compile_minutes=12)
            name = loaded["logical_name"]
            try:
                assert loaded["source_revision"] == DEFAULT_CUC_COMMIT, loaded
                for template in ("sign", "word", "tablet", "word"):
                    response = await call("search", corpus=name, template=template, return_type="count")
                    assert isinstance(response, dict) and "error" not in response, response
                    assert response.get("template") == template, response
                    assert type(response.get("total_count")) is int, response
                    assert response["total_count"] == DEFAULT_COUNTS[template], response
                print(json.dumps({"stage": "default-cuc-mcp-count-parity", "source_revision": DEFAULT_CUC_COMMIT,
                                  "counts": DEFAULT_COUNTS}, sort_keys=True), flush=True)
            finally:
                unloaded = await call("unload_corpus", logical_name=name)
                assert unloaded.get("was_loaded"), unloaded


def main() -> None:
    csv = Path(os.environ["BURNS_CSV_DIR"]).resolve(strict=True)
    install_root = Path(os.environ["BURNS_INSTALL_ROOT"]).resolve(strict=True)
    cache = Path(os.environ["AGORA_CORPUS_CACHE"]).resolve()
    assert len(list(csv.glob("*/*.csv"))) >= 45, "full Burns source CSV set is missing"
    resolver = _bundled_context_fabric_resolver(cache_dir=cache)
    default = resolver.prepare("cuc")
    assert default.source_revision == DEFAULT_CUC_COMMIT, default
    assert default.version == DEFAULT_CUC_VERSION, default
    default_api = Fabric(locations=[str(default.path)], modules=[""],
                         silent="deep").loadAll(silent="deep")
    assert default_api is not None, "new CUC default did not load"
    assert {kind: len(default_api.F.otype.s(kind)) for kind in DEFAULT_COUNTS} == DEFAULT_COUNTS
    assert default_api.F.otype.maxSlot == DEFAULT_COUNTS["sign"]
    del default_api
    prepared_parent = resolver.prepare_required_parent(
        "cuc", version="0.2.8", required_revision=CUC_COMMIT,
    )
    assert prepared_parent.source_revision == CUC_COMMIT, prepared_parent.source_revision
    assert prepared_parent.version == "0.2.8"
    before = _hash_warp(prepared_parent.path)

    parent_api = Fabric(locations=[str(prepared_parent.path)], modules=[""],
                        silent="deep").loadAll(silent="deep")
    assert parent_api is not None, "immutable CUC parent did not load"
    slots = parent_api.F.otype.maxSlot
    nodes = parent_api.F.otype.maxNode

    # This is the exact documented researcher command, not a direct internal
    # call that could miss argument parsing or canonical producer authorization.
    assert module_cli([
        "--module", "cuc-burns",
        "--source", str(csv),
        "--cache-dir", str(cache),
        "--install-root", str(install_root),
        "--parent-version", "0.2.8",
    ]) == 0
    module_path = resolver.store.local_feature_module_path("cuc-burns", "tf/0.2.8")
    assert module_path.is_dir()
    assert (module_path / "burns_headword_1.tf").is_file()
    assert (module_path / "burns-feature-module-report.json").is_file()
    assert not set(WARP) & {path.name for path in module_path.iterdir()}
    assert all(path.is_file() and not path.is_symlink() for path in module_path.iterdir())
    receipt = json.loads((module_path / "agora-materialization.json").read_text())
    assert receipt["sandbox"] == "bubblewrap", receipt["sandbox"]
    assert receipt["parent"] == {
        "resource_id": "cuc",
        "version": "0.2.8",
        "source_revision": CUC_COMMIT,
        "relative_path": "tf/0.2.8",
        "trusted": True,
    }, receipt["parent"]

    composed = resolver.prepare_with_modules(
        "cuc", version="0.2.8", modules=("cuc-burns",)
    )
    assert composed.modules and composed.modules[0].resource_id == "cuc-burns"
    assert composed.modules[0].source_revision.startswith("local-")
    assert _hash_warp(prepared_parent.path) == before, "CUC parent warp changed"

    composed_api = Fabric(locations=[str(composed.path)], modules=[""],
                          silent="deep").loadAll(silent="deep")
    assert composed_api is not None, "managed CUC + Burns TF overlay did not load"
    assert composed_api.F.otype.maxSlot == slots, "Burns changed the CUC slot universe"
    assert composed_api.F.otype.maxNode == nodes, "Burns invented/replaced corpus nodes"
    carriers = sum(
        composed_api.F.burns_headword_1.v(word) is not None
        for word in parent_api.F.otype.s("word")
    )
    assert carriers > 0, "real Burns annotations are not queryable on existing CUC word nodes"
    print(json.dumps({
        "status": "ok", "parent_revision": CUC_COMMIT, "tf_version": "0.2.8",
        "slots": slots, "nodes": nodes, "burns_carriers": carriers,
        "sandbox": receipt["sandbox"], "module_snapshot": composed.modules[0].source_revision,
        "parent_warp_unchanged": True,
    }, sort_keys=True), flush=True)
    asyncio.run(verify_context_fabric_mcp(
        cache, expected_slots=slots, expected_carriers=carriers,
    ))


if __name__ == "__main__":
    main()
