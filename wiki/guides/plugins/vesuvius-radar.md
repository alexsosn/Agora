# Vesuvius Radar

Search research updates on the Herculaneum scrolls and the Vesuvius Challenge.

## Use this plugin for

- **Structured search** (`structured-search`)

## Access and resources

Check the upstream links below for access requirements and terms.

## What connects or runs

Claude Code uses Streamable HTTP directly. Codex requires uvx to run the pinned local mcp-proxy bridge. Start with list_views. This service indexes research updates. The check_now tool asks the shared service to refresh sources.

## Local and remote behavior

Runtime mode: `hosted`.
Data mode: `remote`.

## Prerequisites

Use the [installation guide](../installation.md) for current host prerequisites and supported installation paths. Keep client/platform support decisions separate from the plugin's scholarly capabilities; consult the [compatibility guide](../compatibility.md).

## Install

Install `vesuvius-radar@agora` through a supported Agora host. Follow the [short installation path](../installation.md) rather than copying host UI steps from this page.

## First success

> List the tools exposed by Vesuvius Radar and show their descriptions.

Compare the tool list with the upstream documentation before sending research data.

## Typical research tasks

Search research updates on the Herculaneum scrolls and the Vesuvius Challenge.

See the [human scholarly guidance](../scholarly-guidance.md) for direct links to source-specific research-method sections maintained with the agent skills.

Canonical capabilities:

- **Structured search** (`structured-search`)

## Important limitations

Integration status: `experimental`. Check upstream coverage and cite the source edition.

Registered plugin-level advisories:

No structured plugin-level known issues are currently registered.

## Disk, memory, and network

The canonical runtime is hosted and scholarly data are remote; normal provider operations require network access.

## Provenance and licensing

The plugin registry records:

- `software`: `upstream`
- `data`: `upstream-dependent`
- `service_terms`: `upstream-dependent`

These fields describe the plugin/software/service boundary. Corpus, edition, annotation, or hosted-data rights can remain resource- or upstream-specific.

## Troubleshooting

Start from [symptom-based troubleshooting](../troubleshooting.md), with [compatibility and known limitations](../compatibility.md#current-upstream-limitations) for client and upstream boundaries.

Check the upstream service and your client's connection settings.

## Upstream

- Homepage/docs: https://github.com/ChaseHendrick/Scrolls/tree/main/spaces/vesuvius-radar
- Service endpoint: https://sharpmeow-vesuvius-radar.hf.space/mcp
