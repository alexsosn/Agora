# UgaritOCR

Recognize printed Ugaritic transliteration with diacritics in scans and rebuild searchable PDFs.

## Use this plugin for

- **Optical character recognition** (`optical-character-recognition`)

## Access and resources

Check the upstream links below for access requirements and terms.

## What connects or runs

Follow the [local setup guide](../source-mcp-setup.md#ugarit-ocr) before installing. Both clients require `ugarit-ocr-mcp` on PATH. Recognition runs locally. Download a checkpoint first. Use printed Latin transliteration only. Photographs of cuneiform tablets are outside the model’s scope.

## Local and remote behavior

Runtime mode: `local`.
Data mode: `local`.
Runtime type: `Python 3.11`.

## Prerequisites

Use the [installation guide](../installation.md) for current host prerequisites and supported installation paths. Keep client/platform support decisions separate from the plugin's scholarly capabilities; consult the [compatibility guide](../compatibility.md).

## Install

Install `ugarit-ocr@agora` through a supported Agora host. Follow the [short installation path](../installation.md) rather than copying host UI steps from this page.

## First success

> List the tools exposed by UgaritOCR and show their descriptions.

Compare the tool list with the upstream documentation before sending research data.

## Typical research tasks

Recognize printed Ugaritic transliteration with diacritics in scans and rebuild searchable PDFs.

See the [human scholarly guidance](../scholarly-guidance.md) for direct links to source-specific research-method sections maintained with the agent skills.

Canonical capabilities:

- **Optical character recognition** (`optical-character-recognition`)

## Important limitations

Check recognized text against the scan, especially diacritics and column order.

Registered plugin-level advisories:

No structured plugin-level known issues are currently registered.

## Disk, memory, and network

The canonical runtime and data mode are local; disk and memory use depend on the selected corpus and cache state.

## Provenance and licensing

The plugin registry records:

- `software`: `MIT`
- `data`: `upstream-dependent`

These fields describe the plugin/software/service boundary. Corpus, edition, annotation, or hosted-data rights can remain resource- or upstream-specific.

## Troubleshooting

Start from [symptom-based troubleshooting](../troubleshooting.md), with [compatibility and known limitations](../compatibility.md#current-upstream-limitations) for client and upstream boundaries.

Check the upstream service and your client's connection settings.

## Upstream

- Repository: https://github.com/alexsosn/UgaritOCR
- Homepage/docs: https://github.com/alexsosn/UgaritOCR/tree/523f72194dc51ca45ca6cb20ad440242d69cba76
