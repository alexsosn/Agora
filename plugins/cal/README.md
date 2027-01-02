# CAL-MCP (Agora candidate)

Agora launches the [CAL-MCP](https://github.com/alexsosn/CAL-MCP/releases) release pinned in [`runtime-constraints.txt`](runtime-constraints.txt) as a local stdio server using `uvx` and Python 3.11 or later. CAL-MCP retrieves content on demand from the Comprehensive Aramaic Lexicon. See the [upstream standalone integration guide](https://github.com/alexsosn/CAL-MCP/blob/main/docs/integrations/standalone-mcp.md).

Data/service terms are **upstream-dependent**: upstream CAL and underlying editions may have rights distinct from the MIT software license. The generated Claude and Codex manifests are local stdio launchers, not hosted CAL endpoints.

## First successful use

Install uv/uvx, enable CAL in the Agora plugin marketplace, and allow the local `cal-mcp` server to initialize. Listing the tools, including `cal_bibliography_recent` and `cal_convert_script`, requires no CAL request. Only `cal_token_analysis_api`, `cal_line_analysis_api`, `cal_kwic_api`, `cal_colloc_api`, `cal_greek_text_api` and `cal_compare_api` need a key: they read the user's own `CAL_API_KEY` from the server's environment. Agora's generated launchers set no environment and store no key, so without one those tools answer `api_key_required` with CAL's key-request instructions and make no CAL request; the other tools need no key. Agora has not verified keyed use.

To compare Genesis 22:1–3 with a key, call `cal_compare_api` with `{"witness1":"540011","witness2":"51001","passages":"2201-2203"}`. CAL aligns the second text with the first. Without a key, use `cal_targum_parallel` to read a verse side by side. For concordances and collocations use `include_xrefs` to include lexicon cross-references. The old `include_variants` option is no longer accepted.

For one CAL provider reachability smoke, call the published tool with one fixed lookup; perform **one CAL** logical operation, not repeated retries:

```json
{"tool": "cal_lexicon_lookup", "arguments": {"query": "br", "lemma_key": "br N"}}
```

A successful `found` result normally requires no more than two CAL requests: one lexicon browse and, when needed, one entry retrieval. The downstream smoke sets `max_retries=0` with a 25-attempt cap. Stop on HTTP 403 or 429 and follow the upstream request policy.

The generated Codex path returned one `found` lookup with CAL provenance using the pinned release; the [plugin page](../../wiki/guides/plugins/cal.md#important-limitations) names the version and run. Claude and aggregate plugin verification are community.
