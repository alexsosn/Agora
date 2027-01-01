# IIIF MCP

Inspect IIIF manifests, canvases and image service metadata with the code4history server.

## Use this plugin for

- **Feature inspection** (`feature-inspection`)
- **Reference resolution** (`reference-resolution`)

## Access and resources

Check the upstream links below for access requirements and terms.

## What connects or runs

Follow the [local setup guide](../source-mcp-setup.md#iiif-mcp) before installing. Both clients require `iiif-mcp` on PATH. Start with iiif-manifest on https://iiif.io/api/cookbook/recipe/0001-mvm-image/manifest.json. Use trusted public URLs. Access depends on the provider. The e-codices connection reset during testing.

## Local and remote behavior

Runtime mode: `local`.
Data mode: `remote`.
Runtime type: `Node.js`.

## Prerequisites

Use the [installation guide](../installation.md) for current host prerequisites and supported installation paths. Keep client/platform support decisions separate from the plugin's scholarly capabilities; consult the [compatibility guide](../compatibility.md).

## Install

Install `iiif-mcp@agora` through a supported Agora host. Follow the [short installation path](../installation.md) rather than copying host UI steps from this page.

## First success

> List the tools exposed by IIIF MCP and show their descriptions.

Compare the tool list with the upstream documentation before sending research data.

## Typical research tasks

Inspect IIIF manifests, canvases and image service metadata with the code4history server.

See the [human scholarly guidance](../scholarly-guidance.md) for direct links to source-specific research-method sections maintained with the agent skills.

Canonical capabilities:

- **Feature inspection** (`feature-inspection`)
- **Reference resolution** (`reference-resolution`)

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

- Repository: https://github.com/code4history/IIIF_MCP
- Homepage/docs: https://github.com/code4history/IIIF_MCP/tree/57e71e96f200e08dfc96b99058a6b47007f46ab9
