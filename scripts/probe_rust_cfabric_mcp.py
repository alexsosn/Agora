#!/usr/bin/env python3
"""Opt-in upstream Rust MCP compatibility evidence, not an Agora runtime migration."""
from __future__ import annotations

import asyncio
import json
import re
import sys
import time
from datetime import timedelta
from importlib.metadata import version
from pathlib import Path

from scripts.context_fabric_mcp_result import decode_mcp_result


def native_word_count(path: Path) -> int:
    """Independent oracle for the pinned CUC's explicitly ranged otype feature."""
    end = 0
    count = 0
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
            count += stop - start + 1
        end = stop
    if not count:
        raise ValueError("Pinned native source has no word ranges")
    return count


def require_exact_count(payload: object, expected: int) -> None:
    if (
        not isinstance(payload, dict)
        or "error" in payload
        or type(payload.get("total_count")) is not int
        or payload["total_count"] != expected
    ):
        raise ValueError(f"Expected exact native word count {expected}; received {payload!r}")


async def probe(corpus: Path, expected: int) -> dict:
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
            return {
                "startup_seconds": round(initialized, 6),
                "first_count": first["total_count"],
                "cached_count_query": cached["total_count"],
                "page_cache_count": page["cached_count"],
                "page_truncated": page["results_truncated"],
            }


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
        expected = native_word_count(corpus / "otype.tf")
        if expected != 27770:
            raise ValueError(f"Unexpected pinned CUC word count: {expected}")
        report["native_count"] = expected
        if (corpus / ".cfr").exists() or (corpus / ".cfm").exists():
            raise ValueError("Expected a fresh native corpus, not an existing cache")
        for attempt in ("first_process", "second_process"):
            result = asyncio.run(probe(corpus, expected))
            result["process"] = attempt
            compiled = corpus / ".cfr"
            result["cfr_files"] = sum(p.is_file() for p in compiled.rglob("*"))
            result["cfr_bytes"] = sum(p.stat().st_size for p in compiled.rglob("*") if p.is_file())
            report["runs"].append(result)
            if not result["cfr_files"]:
                raise ValueError("No Rust compiled cache was observed")
    except Exception as exc:
        report["error"] = repr(exc)
        raise
    finally:
        output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
