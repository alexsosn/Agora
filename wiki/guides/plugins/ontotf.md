# ontoTF MCP

Discover reviewed ontology mappings and cross-corpus native selectors for Text-Fabric; use alongside Context-Fabric MCP.

## Use this plugin for

- **Ontology lookup** (`ontology-lookup`)
- **Semantic mapping** (`semantic-mapping`)
- **Cross corpus interoperability** (`cross-corpus-interoperability`)

## Access and resources

The local ontoTF MCP reads the installed XML mapping catalog. Install Context-Fabric separately to acquire and query corpus data. Catalog IDs and TF dataset versions must be checked against the selected resource.

## What connects or runs

Launch the merged ontoTF 0.2.0rc1 source at an immutable Git commit via uvx (Python 3.12, optional MCP extra). Local read-only mapping lookup; no corpus acquisition or execution.

## Local and remote behavior

Runtime mode: `local`.
Data mode: `local`.
Runtime type: `python`.

## Prerequisites

Use the [installation guide](../installation.md) for current host prerequisites and supported installation paths. Keep client/platform support decisions separate from the plugin's scholarly capabilities; consult the [compatibility guide](../compatibility.md).

## Install

Install `ontotf@agora` through a supported Agora host. Follow the [short installation path](../installation.md) rather than copying host UI steps from this page.

## First success

> Discover the reviewed native word selectors for OLiA Noun in ExtraBiblical TF 0.2; report original selectors, source evidence and versions before running a corpus query.

Follow the [first-success walkthrough](../first-success/ontotf.md) for a short post-installation workflow, expected success signal, and interpretation limits.

## Typical research tasks

Follow the upstream [agent skill](https://github.com/alexsosn/ontoTF/blob/51f18f30efaf5479e0db2bb3d7d494754d31f9e6/skills/ontotf-mapping/SKILL.md) and [MCP guide](https://github.com/alexsosn/ontoTF/blob/51f18f30efaf5479e0db2bb3d7d494754d31f9e6/docs/agent-mcp.md). Use Context-Fabric for native searches on the actual loaded corpus.

See the [human scholarly guidance](../scholarly-guidance.md) for direct links to source-specific research-method sections maintained with the agent skills.

Canonical capabilities:

- **Ontology lookup** (`ontology-lookup`)
- **Semantic mapping** (`semantic-mapping`)
- **Cross corpus interoperability** (`cross-corpus-interoperability`)

## Important limitations

The plugin is experimental in Agora until generated launch paths have been observed. The server does not establish individual cross-corpus identity, authenticate corpus bytes, align tokens or write mappings. An unmapped selector is not evidence that a phenomenon is absent. Upstream authored code and mapping metadata are MIT; bundled OLiA ontology data are CC BY 3.0. Corpus data have independent rights.

Registered plugin-level advisories:

No structured plugin-level known issues are currently registered.

## Disk, memory, and network

The canonical runtime and data mode are local; disk and memory use depend on the selected corpus and cache state. First launch requires package installation from Git and a compatible Python interpreter; mapping lookup itself is local and does not download any corpus.

## Provenance and licensing

The plugin registry records:

- `software`: `MIT`
- `data`: `component-specific`
- `service_terms`: `upstream-dependent`

These fields describe the plugin/software/service boundary. Corpus, edition, annotation, or hosted-data rights can remain resource- or upstream-specific.

## Troubleshooting

Start from [symptom-based troubleshooting](../troubleshooting.md), with [compatibility and known limitations](../compatibility.md#current-upstream-limitations) for client and upstream boundaries.

For a failed launch, inspect uvx, Python 3.12 and the preserved error. If a mapping version differs from the loaded dataset, stop and inspect the source metadata.

## Upstream

- Repository: https://github.com/alexsosn/ontoTF
- Homepage/docs: https://github.com/alexsosn/ontoTF/blob/51f18f30efaf5479e0db2bb3d7d494754d31f9e6/docs/agent-mcp.md
