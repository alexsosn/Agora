#!/usr/bin/env python3
"""Exercise the two real generated MCP launches on one pinned TF source.

This is a bounded integration smoke, not an autonomous client-application test.
Do not publish corpus text or reinterpret ontoTF mapping semantics here.
"""
from __future__ import annotations

import asyncio
import json
import sys
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.smoke_mcp_plugin import (
    _json_object_from_tool_result, _tool_failed, _working_directory,
    load_plugin_connection,
)

SOURCE = "ETCBC/extrabiblical"
SOURCE_REVISION = "9a56288e6777bad6328856acf055c780e65dd5d9"
VERSION = "0.2"
CORPUS = "extrabiblical"
TARGET = "http://purl.org/olia/olia.owl#Noun"
EXPECTED_COMMON_NOUNS = 12225


def select_mapping(result: dict[str, Any]) -> dict[str, Any]:
    """Select the actual reviewed common-noun row from the reverse lookup."""
    rows = result.get("mappings")
    if not isinstance(rows, list) or "next_offset" not in result or result["next_offset"] is not None:
        raise RuntimeError("Expected complete bounded mapping response")
    expected = {
        "corpus": CORPUS, "source": SOURCE, "corpus_version": VERSION,
        "kind": "value", "node": "word", "feature": "sp", "value": "subs",
        "target": TARGET, "relation": "exact", "scope": "category",
        "evidence": f"https://github.com/{SOURCE}/tree/{SOURCE_REVISION}",
    }
    matches = [
        row for row in rows
        if isinstance(row, dict) and all(row.get(key) == value for key, value in expected.items())
    ]
    if len(matches) != 1:
        raise RuntimeError("Expected one exact source-pinned common-noun mapping")
    return matches[0]


def build_template(mapping: dict[str, Any]) -> str:
    row = select_mapping({"mappings": [mapping], "next_offset": None})
    return f"{row['node']} {row['feature']}={row['value']}"


def check_source(result: dict[str, Any], mapping: dict[str, Any]) -> str:
    logical_name = result.get("logical_name")
    if (
        result.get("resource_id") != mapping["corpus"]
        or result.get("version") != mapping["corpus_version"]
        or result.get("source_revision") != SOURCE_REVISION
        or result.get("modules") != []
        or not isinstance(logical_name, str) or not logical_name
    ):
        raise RuntimeError("Selected Context-Fabric dataset is not the mapped native source")
    return logical_name


@asynccontextmanager
async def session_for(plugin: str, *, environment: dict[str, str] | None = None):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    launch = load_plugin_connection(plugin, client="codex")
    if launch.transport != "stdio" or launch.command is None or launch.cwd is None:
        raise RuntimeError(f"Expected generated local stdio launch for {plugin}")
    env = {**(launch.env or {}), **(environment or {})}
    params = StdioServerParameters(command=launch.command, args=list(launch.args), env=env or None)
    with _working_directory(launch.cwd):
        async with stdio_client(params) as (reader, writer):
            async with ClientSession(reader, writer) as session:
                await session.initialize()
                yield session


async def call(session, plugin: str, tool: str, arguments: dict[str, Any], *, timeout: int = 45):
    # The locked SDK v2 forwards timeout values to AnyIO (seconds, not
    # timedelta). Use our own asyncio deadline, independent of SDK units.
    async with asyncio.timeout(timeout):
        result = await session.call_tool(tool, arguments=arguments)
    return _json_object_from_tool_result(result, plugin_id=plugin, tool_name=tool)


async def prepare_source(session, mapping: dict[str, Any]) -> dict[str, Any]:
    # An explicit revision is a cache-only selection in Agora. On a cold
    # installation refresh the upstream default ref, then fail closed unless
    # the observed revision agrees with the mapping. Never query a substitute.
    args = {"resource_id": mapping["corpus"], "version": mapping["corpus_version"]}
    prepared = await call(session, "context-fabric", "prepare_corpus",
                          {**args, "source_mode": "require-fresh"}, timeout=180)
    check_source(prepared, mapping)
    if prepared.get("source_revision_verified") is not True:
        raise RuntimeError("Fresh source revision was not verified")
    return {**args, "source_revision": prepared["source_revision"]}


async def run() -> dict[str, Any]:
    # Separate client sessions mirror separately installed plugins. No shared
    # in-process corpus handles, hidden Python API or manually injected mapping.
    async with session_for("ontotf") as ontotf:
        names = {tool.name for tool in (await ontotf.list_tools()).tools}
        if not {"ontotf_list_corpora", "ontotf_find_by_target"} <= names:
            raise RuntimeError("Missing mapping discovery tools")
        catalog = await call(ontotf, "ontotf", "ontotf_list_corpora", {})
        if not any(
            row.get("corpus") == CORPUS and VERSION in row.get("versions", [])
            and SOURCE in row.get("sources", [])
            for row in catalog["corpora"]
        ):
            raise RuntimeError("Required source/version absent from ontoTF catalog")
        args = {"target": TARGET, "corpus": CORPUS, "corpus_version": VERSION,
                "kind": "value", "limit": 50}
        mapping = select_mapping(await call(ontotf, "ontotf", "ontotf_find_by_target", args))
        invalid = await ontotf.call_tool("ontotf_find_by_target", arguments={
            **args, "corpus_version": "2099",
        })
        if not _tool_failed(invalid):
            raise RuntimeError("ontoTF accepted an incompatible version")

    template = build_template(mapping)
    async with asyncio.timeout(250):
        with tempfile.TemporaryDirectory(prefix="agora-ontotf-joint-") as cache:
            env = {"AGORA_CORPUS_CACHE": cache, "AGORA_CORPUS_ACQUISITION_MAX_MINUTES": "3"}
            async with session_for("context-fabric", environment=env) as cf:
                names = {tool.name for tool in (await cf.list_tools()).tools}
                required = {"describe_available_corpus", "prepare_corpus", "load_corpus",
                            "unload_corpus", "describe_corpus", "list_features", "search",
                            "get_node_features"}
                if not required <= names:
                    raise RuntimeError(f"Missing corpus tools: {sorted(required - names)}")
                resource = await call(cf, "context-fabric", "describe_available_corpus",
                                      {"resource_id": CORPUS})
                if resource.get("repository") != mapping["source"]:
                    raise RuntimeError("Context-Fabric resource repository does not match mapping")
                args = await prepare_source(cf, mapping)
                loaded = await call(cf, "context-fabric", "load_corpus", {
                    **args, "source_mode": "offline", "features": ["sp", "g_word"],
                    "max_compile_gb": 1.0, "max_compile_minutes": 2.0,
                }, timeout=150)
                logical_name = loaded.get("logical_name")
                try:
                    logical_name = check_source(loaded, mapping)
                    overview = await call(cf, "context-fabric", "describe_corpus",
                                          {"corpus": logical_name})
                    if not any(row.get("type") == mapping["node"]
                               for row in overview["node_types"]):
                        raise RuntimeError("Mapped node type is absent from loaded schema")
                    features = await call(cf, "context-fabric", "list_features",
                                          {"corpus": logical_name, "node_types": [mapping["node"]]})
                    if not any(row.get("name") == mapping["feature"]
                               for row in features["features"]):
                        raise RuntimeError("Mapped feature is absent from loaded schema")
                    search_args = {"template": template, "corpus": logical_name}
                    count = await call(cf, "context-fabric", "search",
                                       {**search_args, "return_type": "count"})
                    page = await call(cf, "context-fabric", "search",
                                      {**search_args, "return_type": "results", "limit": 3})
                    if count.get("total_count") != EXPECTED_COMMON_NOUNS or page.get(
                        "total_count"
                    ) != EXPECTED_COMMON_NOUNS:
                        raise RuntimeError(f"Unexpected native common-noun count: {count}")
                    results = page.get("results")
                    if not isinstance(results, list) or len(results) != 3:
                        raise RuntimeError("Expected exactly three bounded native results")
                    ids = [row[0]["node"] for row in results]
                    if len(set(ids)) != 3 or any(type(node) is not int or node < 1 for node in ids):
                        raise RuntimeError("Invalid native result node IDs")
                    observed = await call(cf, "context-fabric", "get_node_features", {
                        "nodes": ids, "features": [mapping["feature"]], "corpus": logical_name,
                    })
                    if {row["node"] for row in observed["nodes"]} != set(ids) or any(
                        row.get("type") != mapping["node"]
                        or row.get(mapping["feature"]) != mapping["value"]
                        for row in observed["nodes"]
                    ):
                        raise RuntimeError("Returned native nodes disagree with requested selector")
                finally:
                    if isinstance(logical_name, str) and logical_name:
                        unloaded = await call(cf, "context-fabric", "unload_corpus",
                                              {"logical_name": logical_name})
                        if unloaded.get("was_loaded") is not True:
                            raise RuntimeError("Expected loaded corpus lease to be released")
    return {
        "status": "ok", "client_execution": "generic-harness",
        "client_configuration": "codex", "source": SOURCE, "source_revision": SOURCE_REVISION,
        "corpus_version": VERSION, "mapping": mapping, "query": template,
        "count": EXPECTED_COMMON_NOUNS, "sample_node_ids": ids,
        "wrong_version_rejected": True, "unloaded": True,
    }


if __name__ == "__main__":
    async def bounded():
        async with asyncio.timeout(330):
            return await run()
    print(json.dumps(asyncio.run(bounded()), indent=2, ensure_ascii=False))
