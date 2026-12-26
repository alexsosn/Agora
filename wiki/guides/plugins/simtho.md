# SIMTHO Syriac Thesaurus MCP

Read-only concordance, frequency, collocation, keyword and bibliographic metadata tools for SIMTHO, the Syriac Thesaurus, via the published SIMTHO-MCP server.

## Use this plugin for

- **Corpus discovery** (`corpus-discovery`)
- **Structured search** (`structured-search`)
- **Full text search** (`full-text-search`)
- **Passage retrieval** (`passage-retrieval`)
- **Reference resolution** (`reference-resolution`)

## Access and resources

SIMTHO-MCP is a native Rust stdio MCP server installed from the published `simtho-mcp==0.5.0` PyPI wheel and launched with `--live`. It queries Beth Mardutho's remote SIMTHO corpus on demand; Agora never downloads or mirrors the corpus. It also looks up words in SEDRA. `sedra_local_search`, `sedra_local_get` and `sedra_match_cal_entry` need a SEDRA release the user downloads: Agora's launchers pass no `--sedra-data`, so without it they answer `local_data_not_configured`.

## What connects or runs

The pinned upstream simtho-mcp release is a native Rust executable distributed in platform wheels and launched with uvx over local stdio with its explicit --live opt-in; SIMTHO data remain remote and the adapter is not hosted by Agora.

## Local and remote behavior

Runtime mode: `local`.
Data mode: `remote`.
Runtime type: `python`.

## Prerequisites

Use the [installation guide](../installation.md) for current host prerequisites and supported installation paths. Keep client/platform support decisions separate from the plugin's scholarly capabilities; consult the [compatibility guide](../compatibility.md).

## Install

Install `simtho@agora` through a supported Agora host. Follow the [short installation path](../installation.md) rather than copying host UI steps from this page.

## First success

> Use `simtho_search` with text `ܕܪܕ`, kind `word` and page_size `1`, then `simtho_hit_metadata` for the returned token position and document_id. Report the corpus version, raw Syriac text and provider citation fields.

Follow the [first-success walkthrough](../first-success/simtho.md) for a short post-installation workflow, expected success signal, and interpretation limits.

## Typical research tasks

Use the published [SIMTHO-MCP installation guide](https://github.com/alexsosn/SIMTHO-MCP/blob/v0.5.0/docs/installation.md), [feature coverage](https://github.com/alexsosn/SIMTHO-MCP/blob/v0.5.0/docs/feature-parity.md) and the [Agora SIMTHO handoff](../../../plugins/simtho/README.md). Keep the corpus version, exact query, retrieval scope and source locators visible.

See the [human scholarly guidance](../scholarly-guidance.md) for direct links to source-specific research-method sections maintained with the agent skills.

Canonical capabilities:

- **Corpus discovery** (`corpus-discovery`)
- **Structured search** (`structured-search`)
- **Full text search** (`full-text-search`)
- **Passage retrieval** (`passage-retrieval`)
- **Reference resolution** (`reference-resolution`)

## Important limitations

The generated Codex stdio path is verified by one observed `simtho_search` with 0.5.0 ([run](https://github.com/alexsosn/Agora/actions/runs/52016813793)), while Claude integration and aggregate plugin status remain community. Corpus-local token positions are not stable across versions, retrieval errors are not zero results, and raw lemma/POS annotations are not contextually disambiguated. SIMTHO data and terms are upstream-dependent and not relicensed by MIT.

Registered plugin-level advisories:

No structured plugin-level known issues are currently registered.

## Disk, memory, and network

The canonical runtime is local while scholarly data are remote; normal provider operations require network access. Every live tool call is at most one SIMTHO request. Upstream allows at most six request starts per minute in total, one request in flight, no retries, and stops on HTTP 401/403/429/503. Do not paginate automatically or harvest the corpus.

## Provenance and licensing

The plugin registry records:

- `software`: `MIT`
- `data`: `upstream-dependent`
- `service_terms`: `upstream-dependent`

These fields describe the plugin/software/service boundary. Corpus, edition, annotation, or hosted-data rights can remain resource- or upstream-specific.

## Troubleshooting

Start from [symptom-based troubleshooting](../troubleshooting.md), with [compatibility and known limitations](../compatibility.md#current-upstream-limitations) for client and upstream boundaries.

For HTTP 429, a refusal, a cooldown or upstream outages, see [remote lookup recovery](../troubleshooting.md#remote-lookup-fails); the server stops after a refusal, so do not retry.

## Upstream

- Repository: https://github.com/alexsosn/SIMTHO-MCP
- Homepage/docs: https://github.com/alexsosn/SIMTHO-MCP/releases
