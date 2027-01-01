# BHt

Explore the Biblia Hebraica transcripta database with morphological and syntactic queries.

## Use this plugin for

- **Corpus discovery** (`corpus-discovery`)
- **Structured search** (`structured-search`)
- **Feature inspection** (`feature-inspection`)

## Access and resources

Check the upstream links below for access requirements and terms.

## What connects or runs

Both clients use uvx with Python 3.13 and bht-mcp==0.3.2 over stdio. Start with bht_list_books. The upstream server queries the LMU Munich website and stores a local cache in ~/.bht. The book list alone does not establish website availability.

## Local and remote behavior

Runtime mode: `local`.
Data mode: `remote`.
Runtime type: `python`.

## Prerequisites

Use the [installation guide](../installation.md) for current host prerequisites and supported installation paths. Keep client/platform support decisions separate from the plugin's scholarly capabilities; consult the [compatibility guide](../compatibility.md).

## Install

Install `bht@agora` through a supported Agora host. Follow the [short installation path](../installation.md) rather than copying host UI steps from this page.

## First success

> List the tools exposed by BHt and show their descriptions.

Compare the tool list with the upstream documentation before sending research data.

## Typical research tasks

Explore the Biblia Hebraica transcripta database with morphological and syntactic queries.

See the [human scholarly guidance](../scholarly-guidance.md) for direct links to source-specific research-method sections maintained with the agent skills.

Canonical capabilities:

- **Corpus discovery** (`corpus-discovery`)
- **Structured search** (`structured-search`)
- **Feature inspection** (`feature-inspection`)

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

- Homepage/docs: https://pypi.org/project/bht-mcp/0.3.2/
