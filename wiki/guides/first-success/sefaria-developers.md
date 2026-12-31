# Inspect the Sefaria text API

## Start after installation

Enable sefaria-developers@agora in Claude Code or Codex with uv installed.

## Try this

Ask for search-endpoints with pattern texts, then get-endpoint with method GET and path /api/v3/texts/{tref}.

## What success looks like

The response describes the text reference parameter. No API key is needed.

## Interpretation limits

This describes an API contract. Use sefaria@agora for the passage itself.

## Next steps

See [Sefaria Developers](../plugins/sefaria-developers.md) for optional local setup.

For a topic search with a personal key, ask Developers to run `sefaria_semantic_search` with query Sabbath and result_limit 1. This consumes one search from your project quota. See [key setup](../../../plugins/sefaria-developers/README.md#personal-key).
