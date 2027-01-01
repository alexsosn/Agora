# Agora researcher user guide

Use this page to choose the shortest path for a research task. You can start here without learning Agora's internal implementation vocabulary.

| I want to… | Start here |
|---|---|
| **Get started** | [Install the plugin you need](installation.md) |
| **Browse plugins** | [Choose a plugin by research task](../../README.md#choosing-a-plugin) |
| **Browse resources** | [Browse the resource catalog](resources.md) |
| **Scholarly methods** | [Scholarly guidance](scholarly-guidance.md) |
| **Research tutorials / recipes** | [Start from the current example prompts](../../README.md#example-prompts) |
| **Walkthroughs** | [Cognitive walkthroughs](cognitive-walkthroughs.md) |
| **Compatibility** | [Check client, platform, and known limitations](compatibility.md) |
| **Troubleshooting** | [Start from the symptom you see](troubleshooting.md) |

## How Agora fits together

```text
Agora marketplace
├─ Context-Fabric plugin → scholarly resources/corpora (for example BHSA)
├─ Perseus plugin → Perseus/Scaife service
├─ Sefaria plugin → Sefaria service
├─ SEDRA plugin → SEDRA IV service
├─ CAL plugin → remote CAL service via local CAL-MCP
├─ ontoTF plugin → local ontology mappings
└─ SIMTHO plugin → remote SIMTHO Syriac corpus via local SIMTHO-MCP
```

- **Marketplace** — the place from which you discover and install Agora plugins.
- **Plugin** — an installable integration that gives the agent access to a scholarly tool or service.
- **Resource/corpus** — a scholarly dataset selected through a plugin when that plugin offers multiple datasets.
- **Skill** — research guidance used by the agent to apply existing plugin/resource capabilities and conventions correctly.

For BHSA, **install Context-Fabric**. BHSA is a corpus/resource, **not a plugin**. Perseus, Sefaria, SEDRA, CAL and SIMTHO usually work by installing their plugin and using the corresponding remote service directly; CAL and SIMTHO launch local published stdio adapters.

## Get started

If you already know which plugin you need, follow the [installation guide](installation.md). It covers Claude Code, managed ChatGPT/Codex workspace import, local Codex testing, prerequisites, updates, and removal.

If you are not sure which plugin fits the question, use [Choose a plugin](../../README.md#choosing-a-plugin) first. After installation, the current [example prompts](../../README.md#example-prompts) give small starting requests for Context-Fabric, Perseus, Sefaria, SEDRA, and CAL.

## Browse plugins

The current [plugin chooser](../../README.md#choosing-a-plugin) maps common research tasks to the available plugins without requiring internal marketplace terminology. For a pre-install decision, open the matching detail page:

- [Context-Fabric](plugins/context-fabric.md)
- [Perseus](plugins/perseus.md)
- [Sefaria](plugins/sefaria.md)
- [PyAegean](plugins/pyaegean.md) (experimental) — Search Aegean inscriptions and explore Ancient Greek texts with PyAegean.
- [BHt](plugins/bht.md) (experimental) — Explore the Biblia Hebraica transcripta database with morphological and syntactic queries.
- [CDLI](plugins/cdli.md) (experimental) — Search the Cuneiform Digital Library Initiative and retrieve artifact metadata and inscriptions.
- [Logeionicon](plugins/logeionicon.md) (experimental) — Look up Ancient Greek words, analyze forms and manage personal favorites through Logeionicon.
- [Apud](plugins/apud.md) (experimental) — Inspect IIIF canvases and regions and anchor transcription annotations to their coordinates.
- [IIIF MCP](plugins/iiif-mcp.md) (experimental) — Inspect IIIF manifests, canvases and image service metadata with the code4history server.
- [Vesuvius Radar](plugins/vesuvius-radar.md) (experimental) — Search research updates on the Herculaneum scrolls and the Vesuvius Challenge.
- [Shamela](plugins/shamela.md) (experimental) — Search classical Islamic books and retrieve passages through Quran Gallery.
- [Tafsir](plugins/tafsir.md) (experimental) — Find Quranic verses and compare commentary sources through Tafsir.
- [Royal Archives](plugins/royal-archives.md) (experimental) — Search Orthodox scripture and patristic texts in Royal Archives.
- [Early Church Fathers](plugins/early-church-fathers.md) (experimental) — Find passages from the Church Fathers and inspect their sources.
- [PHI Greek Inscriptions](plugins/phi-greek-inscriptions.md) (experimental) — Search Greek inscriptions and retrieve epigraphic records by reference.
- [Mutqin](plugins/mutqin.md) (experimental) — Search Quranic text, tafsir and hadith through Mutqin.
- [Sefaria Developers](plugins/sefaria-developers.md)
- [SEDRA](plugins/sedra.md)
- [CAL](plugins/cal.md)
- [ontoTF](plugins/ontotf.md)
- [SIMTHO](plugins/simtho.md)

Each page uses the same structure for capabilities, local/remote behavior, installation, first success, limitations, costs, licensing, troubleshooting, and upstream links.

## Browse resources

Use the [generated scholarly resource catalog](resources.md) to browse the current Context-Fabric corpora and collections by recognizable name, language, discipline, period, rights, integration status, and recorded load cost where available.

Installing Context-Fabric does not download every corpus. Collection members are discovered after installation rather than copied wholesale into the static catalog. For an unfamiliar or potentially large corpus, use the [safe first-load workflow](context-fabric-cache.md#recommended-first-load-workflow) before loading it.

Perseus, Sefaria, SEDRA, CAL and SIMTHO primarily expose remote scholarly services rather than the same local corpus-selection model, so resource selection differs by plugin.

For corpus-specific interpretation and reproducibility, use the [scholarly guidance](scholarly-guidance.md) index. It links to maintained skill sections rather than copying them.

## Research tutorials / recipes

Start after installation with a bounded walkthrough:

- [Context-Fabric / BHSA](first-success/context-fabric.md)
- [Perseus / Iliad](first-success/perseus.md)
- [Sefaria Developers](first-success/sefaria-developers.md)
- [Sefaria / Genesis](first-success/sefaria.md)
- [SEDRA / Syriac lexicon](first-success/sedra.md)
- [CAL / Aramaic lexicon](first-success/cal.md)
- [ontoTF / ontology mappings](first-success/ontotf.md)
- [SIMTHO / Syriac corpus](first-success/simtho.md)


The current [example prompts](../../README.md#example-prompts) are starting points, not full step-by-step tutorials. They show the intended level of research request while preserving source-specific caveats such as schema inspection and ambiguity handling.

For Context-Fabric, the [cache and cold-load guide](context-fabric-cache.md) also documents the recommended `describe → prepare → load` workflow for unfamiliar or expensive corpora. More complete first-success walkthroughs can be added without changing the installation or compatibility contracts.

## Compatibility

Use [Client and platform compatibility evidence](compatibility.md) when you need to know whether a plugin/client/platform path is currently supported or which upstream limitations affect interpretation.

Compatibility evidence describes integration/runtime observations. It does not certify the scholarly quality or suitability of an upstream corpus, edition, annotation layer, or service.

## Troubleshooting

Start from [troubleshooting by symptom](troubleshooting.md) to distinguish startup, missing plugins, cold loads, disk pressure and upstream provider limitations. Inspect the preserved error and follow the linked plugin, cache or client evidence before retrying or reinstalling.

## Returning users

For updates and removal, use the host-owned flows in [Updating](installation.md#updating) and [Removing](installation.md#removing). Removing the Context-Fabric plugin does not automatically delete corpus cache data; use the cache tools described in the [cache guide](context-fabric-cache.md) when you actually want to reclaim it.

For reproducible corpus work, record the selected resource/version or source revision, the relevant feature names, and the counted unit or query definition rather than relying on an informal result description.

## Project and contributor documentation

Researcher workflows above are the primary documentation path. Repository architecture, release planning, backlog, and historical reviews remain available through the [project wiki index](../README.md). Contributors should start with [CONTRIBUTING.md](../../CONTRIBUTING.md).
