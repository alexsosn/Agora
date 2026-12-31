# Sefaria Developers

Install sefaria-developers@agora with uv in local Claude Code or Codex. Ask for the GET text schema here. Ask sefaria@agora for Genesis 1:1 and its commentaries. Both work without a key.

## Personal key

Ask to run agora_auth_setup. Open the five-minute loopback link if the browser did not open. In [Developer Settings](https://www.sefaria.org/settings/developer), create a project and issue a key with website restrictions off for AI tools ([instructions](https://developers.sefaria.org/docs/how-to-get-and-use-a-sefaria-api-key)). Enter it only in the local masked field. Confirm saving or replacing, or cancel. Keep the client running. Check agora_auth_status afterwards. Use agora_auth_remove and confirm locally to delete. Revoke a leaked key at Sefaria.

The local process uses the current user's macOS Keychain, Windows Credential Manager or Linux Secret Service. Unlock the store if unavailable. There is no file fallback. An optional SEFARIA_API_KEY environment value takes precedence and disables changes until unset and restarted. Remote workers cannot open your local store or browser. Never publish the loopback page.

## Trust boundary

The five documentation tools forward to https://developers.sefaria.org/mcp without credentials. The upstream execute-request accepts arbitrary HAR requests and cannot safely take a model-visible secret. It is omitted. Only sefaria_read_text sends x-api-key directly to HTTPS www.sefaria.org on GET /api/v3/texts/{tref}, for a single English book and verse such as Genesis 1:1. No redirects, configurable headers or proxies. The public text route may succeed anonymously. Stored and successful reads do not prove key validity. Stop on refusal or rate limits.

## Verification on Intel macOS, 2026-12-31

Claude Code 2.1.59 installed and connected both plugins. Disabling Developers left Texts connected. Codex CLI 0.137.0 app-server listed both servers, found the text endpoint and retrieved Genesis 1:1 and links. Texts still retrieved the verse after removing Developers.

The generated-manifest harness separately searched and inspected the GET schema and retrieved Genesis 1:1 on both client paths. Direct Texts MCP checks found Genesis 1:1 via exact and within-book searches for בראשית and returned English translations. Topical search returned HTTP 504 both directly and through Codex. The local browser saved a personal key in macOS Keychain. A separate process retrieved it and the adapter returned verse versions. A manual direct [semantic search](https://developers.sefaria.org/reference/post-knn-search) with one result requested returned HTTP 401 anonymously and HTTP 200 with one result using the stored key. This separate check does not forward credentials to the hosted Texts MCP or enable arbitrary POST requests in the plugin. Automated tests use synthetic secrets. Native Linux and Windows stores remain unverified.
