# Perseus MCP

Access Perseus and Scaife text discovery, CTS passages, and search through tonyjurg/Perseus-mcp.

## Use this plugin for

- **Corpus discovery** (`corpus-discovery`)
- **Passage retrieval** (`passage-retrieval`)
- **Full text search** (`full-text-search`)

## Access and resources

The local plugin connects to remote Perseus and Scaife scholarly text services. There is no Agora-managed local corpus catalog for this plugin.

## What connects or runs

Claude and Codex launch the pinned upstream perseus-mcp package directly through uvx; Agora does not vendor or fork the server. Intel macOS additionally constrains cryptography below 43 because no CPython macOS x86_64 wheel is published after 42.x.

## Local and remote behavior

Runtime mode: `local`.
Data mode: `remote`.
Runtime type: `python`.

## Prerequisites

Use the [installation guide](../installation.md) for current host prerequisites and supported installation paths. Keep client/platform support decisions separate from the plugin's scholarly capabilities; consult the [compatibility guide](../compatibility.md).

## Install

Install `perseus@agora` through a supported Agora host. Follow the [short installation path](../installation.md) rather than copying host UI steps from this page.

## First success

> Discover Homer, resolve an Iliad edition in the service that exposes it, retrieve Iliad 1.1, and report the exact discovered URN and service path.

Follow the [first-success walkthrough](../first-success/perseus.md) for a short post-installation workflow, expected success signal, and interpretation limits.

## Typical research tasks

For agent-side source and routing guidance, see the [Perseus research skill](../../../plugins/perseus/skills/perseus-research/SKILL.md).

See the [human scholarly guidance](../scholarly-guidance.md) for direct links to source-specific research-method sections maintained with the agent skills.

Canonical capabilities:

- **Corpus discovery** (`corpus-discovery`)
- **Passage retrieval** (`passage-retrieval`)
- **Full text search** (`full-text-search`)

## Important limitations

Passage retrieval and Scaife-backed discovery/search remain separate supported paths. Provider-wide CTS navigation is not advertised: legacy CTS metadata/navigation can fail, and merged discovery can include Scaife-only works that CTS resource lookup does not resolve.

Registered plugin-level advisories:

- `perseus/cts-scaife-inventory-routing` — Merged CTS/Scaife author discovery may return Scaife-only works; CTS get_author_resources/get_work_resources can report no match even when Scaife-native tools can retrieve the work.
- `perseus/legacy-cts-malformed-navigation` — Legacy CTS metadata and valid-reference responses can be malformed for otherwise valid discovered editions. Perseus MCP 1.1.0 improves validation and fallbacks; navigation still depends on the references available from the provider.

## Disk, memory, and network

The canonical runtime is local while scholarly data are remote; normal provider operations require network access.

## Provenance and licensing

The plugin registry records:

- `software`: `MIT`
- `data`: `upstream-dependent`

These fields describe the plugin/software/service boundary. Corpus, edition, annotation, or hosted-data rights can remain resource- or upstream-specific.

## Troubleshooting

Start from [symptom-based troubleshooting](../troubleshooting.md), with [compatibility and known limitations](../compatibility.md#current-upstream-limitations) for client and upstream boundaries.

If passage retrieval works but legacy navigation fails, see [Perseus navigation recovery](../troubleshooting.md#perseus-passage-works-but-navigation-fails).

## Upstream

- Repository: https://github.com/tonyjurg/Perseus-mcp
