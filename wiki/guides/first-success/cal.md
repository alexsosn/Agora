# First success: CAL lexicon with provenance

## Start after installation

Install the **CAL** plugin through Agora’s Claude/Codex marketplace. It starts `cal-mcp==0.2.2` locally over stdio. Check that the client lists `cal_lexicon_lookup` and `cal_bibliography_recent` among its 37 tools. Listing tools requires no request to [CAL](https://cal.huc.edu/).

## Try this

Ask the agent: “Use CAL to look up `br`, select `br N`, and report the original lexicon entry and provenance without guessing any inflected-text senses.”

1. Make one explicit MCP call: `cal_lexicon_lookup(query="br", lemma_key="br N")`.
2. On a fresh uncached lookup, a successful `found` result normally takes two upstream GET requests: a bounded browse and a selected lexical entry. A warm process-local cache can avoid repeated requests. Record CAL provenance (source URL and retrieval time) and preserve any supplied ambiguity.
3. If the tool reports no match, truncation, an upstream/network failure or HTTP 403 or 429, keep that outcome explicit. Do not automatically crawl other lemmas or retry a 403 or 429.
4. Report only the supported CAL citation/entry details; avoid guessing period, language, corpus frequency or attested contexts from a single dictionary entry.

## What success looks like

The installed generated-client stdio transport initializes, advertises the expected tools, and returns a structured `found` lexicon entry with source provenance. One such response is a representative reachability test, **not** proof of comprehensive lexicon coverage or production request throughput.

## Interpretation limits

The software is MIT. The underlying CAL data and service terms are **upstream-dependent**. A lexicon entry describes a dictionary resource. To check a manuscript attestation, follow the citation. The generated Codex stdio configuration completed one provenance-bearing `br N` lookup with 0.2.1 ([historical smoke](https://github.com/alexsosn/Agora/actions/runs/47094349794)). Both Codex and Claude paths and aggregate plugin verification remain **community** for 0.2.2 pending version-specific downstream live evidence. These checks cover generated configurations, not the actual-client application. See the [earlier 0.1.0 smoke](https://github.com/alexsosn/Agora/actions/runs/38234918961).

## Next steps

Read the [CAL plugin page](../plugins/cal.md), the [upstream CAL-MCP integration handoff](https://github.com/alexsosn/CAL-MCP/blob/v0.2.2/docs/integrations/standalone-mcp.md), and the [troubleshooting by symptom](../troubleshooting.md#remote-lookup-fails) guide. Use a separate explicit CAL tool call to investigate a manuscript or lexical context.
