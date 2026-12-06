# CAL-MCP (Agora candidate)

Agora launches [CAL-MCP v0.2.2](https://github.com/alexsosn/CAL-MCP/releases/tag/v0.2.2) (`cal-mcp==0.2.2`) as a local stdio server using `uvx` and Python 3.11 or later. CAL-MCP retrieves content on demand from the Comprehensive Aramaic Lexicon. See the [upstream standalone integration guide](https://github.com/alexsosn/CAL-MCP/blob/v0.2.2/docs/integrations/standalone-mcp.md).

Data/service terms are **upstream-dependent**: upstream CAL and underlying editions may have rights distinct from the MIT software license. The generated Claude and Codex manifests are local stdio launchers, not hosted CAL endpoints.

## First successful use

Install uv/uvx, enable CAL in the Agora plugin marketplace, and allow the local `cal-mcp` server to initialize. Listing the 37 tools, including `cal_bibliography_recent`, requires no CAL request.

For one CAL provider reachability smoke, call the published tool with one fixed lookup; perform **one CAL** logical operation, not repeated retries:

```json
{"tool": "cal_lexicon_lookup", "arguments": {"query": "br", "lemma_key": "br N"}}
```

A successful `found` result normally requires two CAL requests, one lexicon browse and one entry retrieval. The downstream smoke sets `max_retries=0` with a 25-attempt cap. Stop on HTTP 403 or 429 and follow the upstream request policy. See the [0.2.2 release notes](https://github.com/alexsosn/CAL-MCP/releases/tag/v0.2.2).

The generated Codex path listed 37 tools and returned one `found` lookup with CAL provenance using `cal-mcp==0.2.1` ([historical run](https://github.com/alexsosn/Agora/actions/runs/47094349794)). Both client paths and aggregate plugin verification are community for 0.2.2 pending version-specific downstream live evidence.
