---
name: ontotf-integration
description: Coordinate the independently installed ontoTF and Context-Fabric MCP plugins and locate the authoritative upstream mapping workflow.
license: MIT
---

# ontoTF and Context-Fabric

This marketplace package launches the pinned upstream ontoTF server. Enable the separate Context-Fabric plugin for corpus discovery and native queries. Use the upstream [ontoTF mapping skill](https://github.com/alexsosn/ontoTF/blob/51f18f30efaf5479e0db2bb3d7d494754d31f9e6/skills/ontotf-mapping/SKILL.md) and [MCP guide](https://github.com/alexsosn/ontoTF/blob/51f18f30efaf5479e0db2bb3d7d494754d31f9e6/docs/agent-mcp.md) for the authoritative domain workflow.

Start with tool discovery in both servers. Keep each server's corpus/resource identifiers separate. Verify the source and dataset version before using a returned selector in a Context-Fabric query. For an uncached repository, resolve a current source using `prepare_corpus` with `source_mode="require-fresh"` and compare the returned revision with the mapping evidence before selecting it explicitly. An explicit revision is cache-only; never treat an updated upstream revision as the mapped revision without verification. If the corpus is unavailable or the mapping evidence is incompatible, report that rather than guessing a substitute.

The Agora package provides installation and launch metadata; mapping semantics and corpus-query behavior remain upstream.
