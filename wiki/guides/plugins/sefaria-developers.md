# Sefaria Developers

Search Sefaria API documentation and inspect endpoint schemas.

## Use this plugin for

- **Api documentation** (`api-documentation`)

## Access and resources

Local uv adapter for remote Sefaria API documentation. Discovery requires no key.

## What connects or runs

Local documentation adapter with optional credential storage and restricted text reads.

## Local and remote behavior

Runtime mode: `local`.
Data mode: `remote`.
Runtime type: `python`.

## Prerequisites

Use the [installation guide](../installation.md) for current host prerequisites and supported installation paths. Keep client/platform support decisions separate from the plugin's scholarly capabilities; consult the [compatibility guide](../compatibility.md).

## Install

Install `sefaria-developers@agora` through a supported Agora host. Follow the [short installation path](../installation.md) rather than copying host UI steps from this page.

## First success

> Search for texts with search-endpoints and inspect the GET schema with get-endpoint.

Follow the [first-success walkthrough](../first-success/sefaria-developers.md) for a short post-installation workflow, expected success signal, and interpretation limits.

## Typical research tasks

See [setup and trusted requests](../../../plugins/sefaria-developers/README.md).

See the [human scholarly guidance](../scholarly-guidance.md) for direct links to source-specific research-method sections maintained with the agent skills.

Canonical capabilities:

- **Api documentation** (`api-documentation`)

## Important limitations

Arbitrary execute-request is disabled. Use Sefaria Texts for passage research.

Registered plugin-level advisories:

No structured plugin-level known issues are currently registered.

## Disk, memory, and network

The canonical runtime is local while scholarly data are remote; normal provider operations require network access.

## Provenance and licensing

The plugin registry records:

- `software`: `MIT`
- `data`: `upstream-dependent`
- `service_terms`: `upstream-dependent`

These fields describe the plugin/software/service boundary. Corpus, edition, annotation, or hosted-data rights can remain resource- or upstream-specific.

## Troubleshooting

Start from [symptom-based troubleshooting](../troubleshooting.md), with [compatibility and known limitations](../compatibility.md#current-upstream-limitations) for client and upstream boundaries.

See [remote lookup recovery](../troubleshooting.md#remote-lookup-fails).

## Upstream

- Homepage/docs: https://developers.sefaria.org/
