# CDLI

Search the Cuneiform Digital Library Initiative and retrieve artifact metadata and inscriptions.

## Use this plugin for

- **Structured search** (`structured-search`)
- **Passage retrieval** (`passage-retrieval`)

## Access and resources

Check the upstream links below for access requirements and terms.

## What connects or runs

Follow the [local setup guide](../source-mcp-setup.md#cdli) before installing. Both clients require `cdli-mcp-server` on PATH. Queries go to cdli.earth. Try get_periods to check catalogue access.

## Local and remote behavior

Runtime mode: `local`.
Data mode: `remote`.
Runtime type: `Node.js`.

## Prerequisites

Use the [installation guide](../installation.md) for current host prerequisites and supported installation paths. Keep client/platform support decisions separate from the plugin's scholarly capabilities; consult the [compatibility guide](../compatibility.md).

## Install

Install `cdli@agora` through a supported Agora host. Follow the [short installation path](../installation.md) rather than copying host UI steps from this page.

## First success

> List the tools exposed by CDLI and show their descriptions.

Compare the tool list with the upstream documentation before sending research data.

## Typical research tasks

Search the Cuneiform Digital Library Initiative and retrieve artifact metadata and inscriptions.

See the [human scholarly guidance](../scholarly-guidance.md) for direct links to source-specific research-method sections maintained with the agent skills.

Canonical capabilities:

- **Structured search** (`structured-search`)
- **Passage retrieval** (`passage-retrieval`)

## Important limitations

Integration status: `experimental`. Check upstream coverage and cite the source edition.

Registered plugin-level advisories:

No structured plugin-level known issues are currently registered.

## Disk, memory, and network

The canonical runtime is local while scholarly data are remote; normal provider operations require network access.

## Provenance and licensing

The plugin registry records:

- `software`: `MIT`
- `data`: `upstream-dependent`

These fields describe the plugin/software/service boundary. Corpus, edition, annotation, or hosted-data rights can remain resource- or upstream-specific.

## Troubleshooting

Start from [symptom-based troubleshooting](../troubleshooting.md), with [compatibility and known limitations](../compatibility.md#current-upstream-limitations) for client and upstream boundaries.

Check the upstream service and your client's connection settings.

## Upstream

- Repository: https://github.com/macayu17/cdli-mcp-server
- Homepage/docs: https://github.com/macayu17/cdli-mcp-server/tree/fb78bae5f734420bf5c5d4566d331e6d92267a74
