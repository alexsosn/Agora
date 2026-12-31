# SIMTHO-MCP (Agora candidate)

Agora launches a [pinned release](runtime-constraints.txt) of [SIMTHO-MCP](https://github.com/alexsosn/SIMTHO-MCP) as a local stdio server using `uvx`. The PyPI wheel contains a native executable, so no Rust toolchain and no Python code are involved. SIMTHO-MCP queries [SIMTHO: The Syriac Thesaurus](https://simtho.bethmardutho.org/), operated by Beth Mardutho, on demand. Agora never downloads or mirrors the corpus. See the upstream [installation guide](https://github.com/alexsosn/SIMTHO-MCP/blob/main/docs/installation.md) and [feature coverage](https://github.com/alexsosn/SIMTHO-MCP/blob/main/docs/feature-parity.md).

**Live opt-in.** Upstream is offline by default. The generated Agora launch passes `--live`, so enabling this plugin is the operator's explicit opt-in to bounded live requests to SIMTHO and SEDRA. The opt-in is not a grant of provider permission. Upstream enforces at most six request starts per minute in total, one request in flight and no retries, and it stops on HTTP 401/403/429/503. Run only one SIMTHO-MCP process at a time.

**SEDRA.** The server also looks up Syriac words in SEDRA within the same request limit. `sedra_local_search`, `sedra_local_get` and `sedra_match_cal_entry`, which suggests SEDRA entries for a CAL entry, need a SEDRA release that you download yourself. Agora's launchers pass no `--sedra-data`, so in this setup those three tools answer `local_data_not_configured`. See the [upstream SEDRA guide](https://github.com/alexsosn/SIMTHO-MCP/blob/main/docs/sedra.md).

Data and service terms are **upstream-dependent**: SIMTHO corpus rights and Beth Mardutho's terms are distinct from the MIT software license, and SEDRA data is CC BY-NC 4.0. The generated Claude and Codex manifests are local stdio launchers, not hosted endpoints.

## First successful use

Install uv/uvx, enable SIMTHO in the Agora plugin marketplace, and allow the local `simtho-mcp` server to initialize. Listing the tools and calling `simtho_status` requires no SIMTHO request.

For one SIMTHO provider reachability smoke, make **one SIMTHO** request with one fixed selective query, without retries:

```json
{"tool": "simtho_search", "arguments": {"text": "ܕܪܕ", "kind": "word", "page_size": 1}}
```

A successful result reports corpus `simthoV4`, one returned hit with a corpus-local token position and source locator, and a reported occurrence count. A retrieval error is not a zero result.
