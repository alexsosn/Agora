# Agora

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25642415.svg)](https://doi.org/10.5281/zenodo.25642415)

<p align="center">
  <img src="assets/agora-logo.png" alt="Agora logo" width="360">
</p>

**Agora is a plugin marketplace that brings scholarly corpora, lexica, textual databases, and research services into AI-assisted philological workflows.**

It lets Claude Code and ChatGPT/Codex use research tools for Biblical Studies, Classics, Syriac, Ugaritic, Hittite, and related fields without requiring every resource to use the same backend or corpus format.

[Agora 1.2.0](wiki/releases/v1.2-notes-complete.md) includes eight plugins.

- **[Context-Fabric](wiki/guides/plugins/context-fabric.md)** — structured local querying of registered Text-Fabric corpora, including BHSA, Ugaritic and Hittite corpora, and large Greek collections.
- **[Perseus](wiki/guides/plugins/perseus.md)** — live Perseus/Scaife text discovery, passage retrieval, and full-text search.
- **[Sefaria Developers](wiki/guides/plugins/sefaria-developers.md)** — inspect API schemas without a key or set up a personal key for restricted reads.
- **[Sefaria](wiki/guides/plugins/sefaria.md)** — Jewish texts, translations, links and commentaries, dictionaries, topics, and manuscript resources through the official Sefaria MCP.
- **[SEDRA](wiki/guides/plugins/sedra.md)** — Syriac word-form and lexeme lookup against SEDRA IV.
- **[CAL](wiki/guides/plugins/cal.md)** — lexicon, texts and bibliography through the locally installed CAL-MCP and remote Comprehensive Aramaic Lexicon.
- **[ontoTF](wiki/guides/plugins/ontotf.md)** — reviewed ontology and cross-corpus mapping discovery alongside Context-Fabric (experimental).
- **[SIMTHO](wiki/guides/plugins/simtho.md)** — concordance, frequency, collocations, keyword comparison and bibliographic metadata over Beth Mardutho's SIMTHO Syriac corpus through the locally installed SIMTHO-MCP.

Additional experimental integrations on this branch

- [PyAegean](wiki/guides/plugins/pyaegean.md) (experimental) — Search Aegean inscriptions and explore Ancient Greek texts with PyAegean.
- [BHt](wiki/guides/plugins/bht.md) (experimental) — Explore the Biblia Hebraica transcripta database with morphological and syntactic queries.
- [CDLI](wiki/guides/plugins/cdli.md) (experimental) — Search the Cuneiform Digital Library Initiative and retrieve artifact metadata and inscriptions.
- [Logeionicon](wiki/guides/plugins/logeionicon.md) (experimental) — Look up Ancient Greek words, analyze forms and manage personal favorites through Logeionicon.
- [Apud](wiki/guides/plugins/apud.md) (experimental) — Inspect IIIF canvases and regions and anchor transcription annotations to their coordinates.
- [IIIF MCP](wiki/guides/plugins/iiif-mcp.md) (experimental) — Inspect IIIF manifests, canvases and image service metadata with the code4history server.
- [Vesuvius Radar](wiki/guides/plugins/vesuvius-radar.md) (experimental) — Search research updates on the Herculaneum scrolls and the Vesuvius Challenge.
- [Shamela](wiki/guides/plugins/shamela.md) (experimental) — Search classical Islamic books and retrieve passages through Quran Gallery.
- [Tafsir](wiki/guides/plugins/tafsir.md) (experimental) — Find Quranic verses and compare commentary sources through Tafsir.
- [Royal Archives](wiki/guides/plugins/royal-archives.md) (experimental) — Search Orthodox scripture and patristic texts in Royal Archives.
- [Early Church Fathers](wiki/guides/plugins/early-church-fathers.md) (experimental) — Find passages from the Church Fathers and inspect their sources.
- [PHI Greek Inscriptions](wiki/guides/plugins/phi-greek-inscriptions.md) (experimental) — Search Greek inscriptions and retrieve epigraphic records by reference.
- [Mutqin](wiki/guides/plugins/mutqin.md) (experimental) — Search Quranic text, tafsir and hadith through Mutqin.

Agora plugins can also include **scholarly skills**: source-specific guidance that tells the agent how to interpret corpus features, avoid common mistakes, and produce more reproducible research queries.

New to Agora? Start with the [Researcher user guide](wiki/guides/README.md) to choose a plugin, install it, check compatibility, find current research examples, or troubleshoot a problem.

## What you can do

With the current plugins you can, for example:

- query morphology and syntax in the **BHSA Hebrew Bible**;
- work with **Ugaritic** and **Hittite** Text-Fabric corpora through the same Context-Fabric plugin;
- discover and load individual works from large **Greek Text-Fabric collections** without installing one plugin per text;
- retrieve passages and search Classical texts through **Perseus/Scaife**;
- fetch source texts, translations, linked commentaries, and other resources from **Sefaria**;
- look up **Syriac** word forms and lexemes in SEDRA;
- inspect **CAL Aramaic lexicon entries** with the published CAL-MCP source provenance;
- ask the agent to inspect corpus schema and annotation before constructing a query instead of guessing feature names;
- keep corpus-specific research guidance alongside the tools that use it.

The [resource catalog](wiki/guides/resources.md) is generated from Agora's canonical registry and lists currently registered corpora and collections. Corpus data are acquired lazily, so installing Context-Fabric does not download the whole catalog.

Context-Fabric also accepts [user-supplied native TF corpora and feature modules](wiki/guides/context-fabric-local-import.md) through `install_local_corpus`, without adding them to the canonical catalog.

## Installation

Agora currently targets **Claude Code** and **ChatGPT/Codex**. You only need to install the plugins relevant to your research.

### Claude Code

Inside Claude Code:

```text
/plugin marketplace add alexsosn/Agora
/plugin install context-fabric@agora
/plugin install perseus@agora
/plugin install sefaria@agora
/plugin install sefaria-developers@agora
/plugin install sedra@agora
/plugin install cal@agora
/plugin install ontotf@agora
/plugin install simtho@agora
/reload-plugins
```

You can install only one or two of these if that is all you need.

### ChatGPT / Codex

If your workspace supports GitHub marketplace import:

1. Open **Workspace settings → Plugins**.
2. Choose **Add → Import marketplace**.
3. Use `https://github.com/alexsosn/Agora` as the source.
4. Leave the path empty; Agora's marketplace file is at the repository root.
5. Import the marketplace and enable the plugins you need.

Agora plugins declare MCP servers. Current GitHub-imported MCP plugins can therefore be labeled **Desktop only**; a Desktop-only plugin cannot run in ChatGPT web. Availability also depends on the current workspace, role, plan, and product surface.

For local Codex development/testing:

```bash
git clone https://github.com/alexsosn/Agora.git
cd Agora
codex plugin marketplace add /absolute/path/to/Agora
codex plugin add context-fabric@agora
```

Replace `context-fabric` with `perseus`, `sefaria`, `sefaria-developers`, `sedra`, `cal`, `ontotf`, or `simtho` as needed.

Most local launch paths use [`uv`](https://docs.astral.sh/uv/). Context-Fabric currently requires Python 3.13; the SEDRA adapter and CAL-MCP require Python 3.11 or later; the ontoTF launch uses Python 3.12.

See the [full installation guide](wiki/guides/installation.md) for prerequisites, updating/removal, Context-Fabric cache management, troubleshooting, and platform details. See the [compatibility and verification guide](wiki/guides/compatibility.md) for the exact Claude Code, Codex, transport, and platform evidence Agora currently claims.

## Example prompts

After installing the relevant plugin, you can ask the agent research questions directly. For example:

```text
Using BHSA, find the distribution of verbal stems for the lexeme MLK and show representative passages. Check the corpus feature names before querying and report the exact features you used.
```

```text
Find Iliad 1.1 in Perseus, retrieve the passage, and show what search or morphological information the current Perseus integration exposes for the first word.
```

```text
Using Sefaria, retrieve Genesis 1:1 in Hebrew and English and show the linked classical commentaries available for that verse.
```

```text
Look up this Syriac word in SEDRA, distinguish the returned word-form data from lexeme data, and preserve ambiguous analyses rather than choosing one silently: ܡܠܟܐ
```

```text
Using CAL, make one bounded cal_lexicon_lookup(query="br", lemma_key="br N") call. Report the entry and exact source provenance, preserve ambiguity and do not retry upstream rate limits.
```

For the complete CAL first lookup procedure, see the [CAL first-success guide](wiki/guides/first-success/cal.md).

For corpus research, Agora's bundled skills encourage the agent to inspect the selected resource's schema, annotation conventions, and limitations before interpreting results.

For cross-corpus mapping discovery, install ontoTF alongside Context-Fabric and try the [ontoTF first-success guide](wiki/guides/first-success/ontotf.md).

## Choosing a plugin

| Research task | Plugin |
|---|---|
| Hebrew Bible morphology and syntax | **[Context-Fabric](wiki/guides/plugins/context-fabric.md)** |
| Ugaritic or Hittite corpus analysis | **[Context-Fabric](wiki/guides/plugins/context-fabric.md)** |
| Structured Greek Text-Fabric corpora | **[Context-Fabric](wiki/guides/plugins/context-fabric.md)** |
| Perseus/Scaife discovery, passages, and search | **[Perseus](wiki/guides/plugins/perseus.md)** |
| Inspect Sefaria API endpoint schemas | **[Sefaria Developers](wiki/guides/plugins/sefaria-developers.md)** |
| Jewish texts, translations, commentaries, dictionaries | **[Sefaria](wiki/guides/plugins/sefaria.md)** |
| Syriac word and lexeme lookup | **[SEDRA](wiki/guides/plugins/sedra.md)** |
| CAL Aramaic lexical forms, passages and bibliography | **[CAL](wiki/guides/plugins/cal.md)** |
| Ontology mapping and cross-corpus category discovery | **[ontoTF](wiki/guides/plugins/ontotf.md)** with Context-Fabric for corpus queries |
| SIMTHO Syriac corpus concordance, frequency and source metadata | **[SIMTHO](wiki/guides/plugins/simtho.md)** |

Agora is designed to add more scholarly tools and services without forcing them into Text-Fabric or any other single data model.

## Verification scope

Agora runs deterministic validation plus live representative-operation checks for the generated Claude and Codex transport paths it claims to support. Separate startup-only checks cover Agora-owned Context-Fabric and SEDRA runtimes on Linux x86_64, Intel macOS x86_64, and Windows x86_64; those checks do not imply other architectures or platforms.

Agora keeps **provider/service health**, **plugin/client integration evidence**, and **resource/data status** separate; an operational or verified integration does not establish scholarly suitability.

A successful integration check does not certify the scholarly quality or suitability of an upstream corpus or service. For the exact client/transport/platform evidence, current provider limitations, and what `verified` means, see the [compatibility and verification guide](wiki/guides/compatibility.md). The underlying evidence model is documented in [`registry/README.md`](registry/README.md).

## Documentation

For research use, start with the [Researcher user guide](wiki/guides/README.md).

- [Installation guide](wiki/guides/installation.md)
- [Compatibility and verification](wiki/guides/compatibility.md)
- [Context-Fabric cache and cold-load safety](wiki/guides/context-fabric-cache.md)

Project architecture, release history, backlog, and review records remain available through the [project wiki index](wiki/README.md). Contributors should use [CONTRIBUTING.md](CONTRIBUTING.md).

## Citing Agora

To cite Agora, use **Cite this repository** on GitHub, which reads [CITATION.cff](CITATION.cff). Its DOI, [10.5281/zenodo.25642415](https://doi.org/10.5281/zenodo.25642415), always leads to the latest release. To cite the exact version you used, take its DOI from the Zenodo page; for Agora 1.1.0 it is [10.5281/zenodo.25642416](https://doi.org/10.5281/zenodo.25642416).

Cite your sources separately: the upstream plugin, the corpus or edition, and the service that supplied the data. Each [plugin page](wiki/guides/README.md#browse-plugins) links to its upstream project and records its licensing. For a reproducible result, also record the plugin version and the source revision or retrieval time that the tools report.

## Contributing

Agora follows an upstream-first model: where a good scholarly MCP or API already exists, the marketplace should normally integrate it rather than fork or vendor it.

A straightforward new philological integration should usually need canonical metadata, launch configuration, scholarly guidance, and smoke tests rather than changes throughout the core.

See [CONTRIBUTING.md](CONTRIBUTING.md) for repository conventions and contribution guidance.
