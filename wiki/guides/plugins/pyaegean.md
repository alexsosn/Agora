# PyAegean

Search Aegean inscriptions and explore Ancient Greek texts with PyAegean.

## Use this plugin for

- **Corpus discovery** (`corpus-discovery`)
- **Passage retrieval** (`passage-retrieval`)
- **Full text search** (`full-text-search`)

## Access and resources

Check the upstream links below for access requirements and terms.

## What connects or runs

Both clients use uvx with Python 3.13 and pyaegean[mcp]==0.87.0 over stdio. Start with list_corpora and data_status. Some collections require separate downloads. The launch installs the MCP extra only.

## Local and remote behavior

Runtime mode: `local`.
Data mode: `hybrid`.
Runtime type: `python`.

## Prerequisites

Use the [installation guide](../installation.md) for current host prerequisites and supported installation paths. Keep client/platform support decisions separate from the plugin's scholarly capabilities; consult the [compatibility guide](../compatibility.md).

## Install

Install `pyaegean@agora` through a supported Agora host. Follow the [short installation path](../installation.md) rather than copying host UI steps from this page.

## First success

> List the tools exposed by PyAegean and show their descriptions.

Compare the tool list with the upstream documentation before sending research data.

## Typical research tasks

Search Aegean inscriptions and explore Ancient Greek texts with PyAegean.

See the [human scholarly guidance](../scholarly-guidance.md) for direct links to source-specific research-method sections maintained with the agent skills.

Canonical capabilities:

- **Corpus discovery** (`corpus-discovery`)
- **Passage retrieval** (`passage-retrieval`)
- **Full text search** (`full-text-search`)

## Important limitations

Integration status: `experimental`. Check upstream coverage and cite the source edition.

Registered plugin-level advisories:

No structured plugin-level known issues are currently registered.

## Disk, memory, and network

Runtime mode is `local` and data mode is `hybrid`; consult the installation and compatibility guides for operational constraints.

## Provenance and licensing

The plugin registry records:

- `software`: `Apache-2.0`
- `data`: `upstream-dependent`

These fields describe the plugin/software/service boundary. Corpus, edition, annotation, or hosted-data rights can remain resource- or upstream-specific.

## Troubleshooting

Start from [symptom-based troubleshooting](../troubleshooting.md), with [compatibility and known limitations](../compatibility.md#current-upstream-limitations) for client and upstream boundaries.

Check the upstream service and your client's connection settings.

## Upstream

- Homepage/docs: https://github.com/ryanpavlicek/pyaegean/wiki/MCP
