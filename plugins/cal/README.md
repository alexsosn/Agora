# CAL-MCP (Agora candidate)

Agora launches [CAL-MCP v0.4.0](https://github.com/alexsosn/CAL-MCP/releases/tag/v0.4.0) (`cal-mcp==0.4.0`) as a local stdio server using `uvx` and Python 3.11 or later. CAL-MCP retrieves content on demand from the Comprehensive Aramaic Lexicon. See the [upstream standalone integration guide](https://github.com/alexsosn/CAL-MCP/blob/v0.4.0/docs/integrations/standalone-mcp.md).

Data/service terms are **upstream-dependent**: upstream CAL and underlying editions may have rights distinct from the MIT software license. The generated Claude and Codex manifests are local stdio launchers, not hosted CAL endpoints.

## First successful use

Install uv/uvx, enable CAL in the Agora plugin marketplace, and allow the local `cal-mcp` server to initialize. Listing the 39 tools, including `cal_bibliography_recent` and `cal_convert_script`, requires no CAL request. Only `cal_token_analysis_api` needs a key: it reads the user's own `CAL_API_KEY` from the server's environment. Agora's generated launchers set no environment and store no key, so without one that tool answers `api_key_required` with CAL's key-request instructions and makes no CAL request; the other 38 tools need no key. Agora has not verified keyed use.

For one CAL provider reachability smoke, call the published tool with one fixed lookup; perform **one CAL** logical operation, not repeated retries:

```json
{"tool": "cal_lexicon_lookup", "arguments": {"query": "br", "lemma_key": "br N"}}
```

A successful `found` result normally requires two CAL requests, one lexicon browse and one entry retrieval. The downstream smoke sets `max_retries=0` with a 25-attempt cap. Stop on HTTP 403 or 429 and follow the upstream request policy. See the [0.4.0 release notes](https://github.com/alexsosn/CAL-MCP/releases/tag/v0.4.0).

The generated Codex path listed 39 tools and returned one `found` lookup with CAL provenance using `cal-mcp==0.4.0` ([run](https://github.com/alexsosn/Agora/actions/runs/RUNID_PENDING)). Claude and aggregate plugin verification are community.
