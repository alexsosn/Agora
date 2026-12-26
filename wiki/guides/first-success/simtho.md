# First success: a SIMTHO concordance hit with its source

## Start after installation

Install the **SIMTHO** plugin through Agora’s Claude/Codex marketplace. It starts `simtho-mcp==0.4.0 --live` locally over stdio. Enabling the plugin is your opt-in to bounded live requests to [SIMTHO](https://simtho.bethmardutho.org/) and to SEDRA, its companion lexicon. Check that the client lists `simtho_search` and `simtho_hit_metadata` among its 21 tools. Listing tools and `simtho_status` make no request to SIMTHO.

## Try this

Ask the agent: “Use SIMTHO to find one occurrence of the Syriac word ܕܪܕ and show its source locator and bibliographic metadata.”

1. Make one call: `simtho_search(text="ܕܪܕ", kind="word", page_size=1)`.
2. Take the hit’s `token_position` and `document_id` from its source locator. Make one more call: `simtho_hit_metadata(token_position=..., document_id=...)`.
3. If a tool reports a refusal, HTTP 429, a cooldown or an upstream error, keep that outcome explicit. Upstream allows at most six request starts per minute and stops on refusal. Do not retry, page automatically or harvest.
4. Report the corpus version, the raw Syriac text exactly as returned (quote `before`, `match` and `after`, which are in reading order), and the provider’s citation fields. Do not normalize diacritics.

## What success looks like

The server initializes, lists the expected tools, and returns one hit with a corpus-local token position, a document identifier and a reported occurrence count. The metadata call then returns the provider’s bibliographic fields for that position. This is a reachability test, **not** proof of complete coverage.

## Interpretation limits

Corpus-local token positions are not stable scholarly identifiers across SIMTHO versions. Occurrence counts are not unique literary attestations. A retrieval error is not absence, and a zero is specific to the exact corpus and query. Raw lemma and POS annotations are not contextually disambiguated, and provider bibliography is not independently verified. The software is MIT; SIMTHO data and Beth Mardutho’s service terms are **upstream-dependent**. The generated Codex stdio path completed one search with 0.4.0 in [run 51827677012](https://github.com/alexsosn/Agora/actions/runs/51827677012). Claude and aggregate plugin verification remain **community**.

## Next steps

Read the [SIMTHO plugin page](../plugins/simtho.md), the upstream [feature coverage](https://github.com/alexsosn/SIMTHO-MCP/blob/v0.4.0/docs/feature-parity.md), and [troubleshooting by symptom](../troubleshooting.md#remote-lookup-fails). For wider context, frequency, collocations or keyword comparison, make separate explicit tool calls with selective queries.
