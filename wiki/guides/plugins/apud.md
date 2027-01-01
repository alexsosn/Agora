# Apud

Inspect IIIF canvases and regions and anchor transcription annotations to their coordinates.

## Use this plugin for

- **Feature inspection** (`feature-inspection`)
- **Reference resolution** (`reference-resolution`)

## Access and resources

Check the upstream links below for access requirements and terms.

## What connects or runs

Both clients use uvx with Python 3.13 and apud-mcp==0.0.2 over stdio. Start with describe_manifest and a public IIIF manifest URL. For example, https://www.e-codices.unifr.ch/metadata/iiif/csg-0390/manifest.json describes Cod. Sang. 390. Use only material you are allowed to access and annotate.

## Local and remote behavior

Runtime mode: `local`.
Data mode: `remote`.
Runtime type: `python`.

## Prerequisites

Use the [installation guide](../installation.md) for current host prerequisites and supported installation paths. Keep client/platform support decisions separate from the plugin's scholarly capabilities; consult the [compatibility guide](../compatibility.md).

## Install

Install `apud@agora` through a supported Agora host. Follow the [short installation path](../installation.md) rather than copying host UI steps from this page.

## First success

> List the tools exposed by Apud and show their descriptions.

Compare the tool list with the upstream documentation before sending research data.

## Typical research tasks

Inspect IIIF canvases and regions and anchor transcription annotations to their coordinates.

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

- `software`: `Apache-2.0`
- `data`: `upstream-dependent`

These fields describe the plugin/software/service boundary. Corpus, edition, annotation, or hosted-data rights can remain resource- or upstream-specific.

## Troubleshooting

Start from [symptom-based troubleshooting](../troubleshooting.md), with [compatibility and known limitations](../compatibility.md#current-upstream-limitations) for client and upstream boundaries.

Check the upstream service and your client's connection settings.

## Upstream

- Homepage/docs: https://github.com/cadeos/apud/tree/main/packages/mcp
