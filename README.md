# Agora

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25642415.svg)](https://doi.org/10.5281/zenodo.25642415)

<p align="center">
  <img src="assets/agora-logo.png" alt="Agora logo" width="360">
</p>

**Agora is a plugin marketplace for philology and textual research in Claude Code and ChatGPT/Codex.** Choose a plugin by the question you want to answer, then install only the tools you need.

[What’s new in 1.3.0](wiki/releases/v1.3-notes-complete.md) · [Installation](#installation) · [Example prompts](#example-prompts) · [Researcher user guide](wiki/guides/README.md)

## Choosing a plugin

Browse 22 plugins by research area. Each plugin page explains access, prerequisites and a first query. CDLI, Logeionicon, IIIF MCP and UgaritOCR need [local setup](wiki/guides/source-mcp-setup.md).

### Ancient Near East and Ugaritic studies

| Plugin | Use it to |
|---|---|
| [CDLI](wiki/guides/plugins/cdli.md) | Find cuneiform artifacts by period or provenance and retrieve inscriptions. |
| [UgaritOCR](wiki/guides/plugins/ugarit-ocr.md) | Turn printed Ugaritic transliteration into searchable text. For encoded Ugaritic or Hittite corpora, use Context-Fabric. |

### Hebrew Bible and Jewish studies

| Plugin | Use it to |
|---|---|
| [BHt](wiki/guides/plugins/bht.md) | Explore Hebrew morphology and sentence structure in Biblia Hebraica transcripta. |
| [Sefaria](wiki/guides/plugins/sefaria.md) | Read Jewish texts alongside translations, linked commentaries and dictionaries. |
| [Sefaria Developers](wiki/guides/plugins/sefaria-developers.md) | Check API schemas and set up supported searches with a personal key. |

### Aramaic and Syriac studies

| Plugin | Use it to |
|---|---|
| [CAL](wiki/guides/plugins/cal.md) | Look up Aramaic words in the Comprehensive Aramaic Lexicon and follow attestations and bibliography. |
| [SEDRA](wiki/guides/plugins/sedra.md) | Identify a Syriac word form and its lexeme. |
| [SIMTHO](wiki/guides/plugins/simtho.md) | Compare Syriac frequencies, collocations and concordance lines in context. |

### Classics, Aegean scripts and epigraphy

| Plugin | Use it to |
|---|---|
| [Logeionicon](wiki/guides/plugins/logeionicon.md) | Parse Ancient Greek forms, compare dictionary entries and save words. |
| [Perseus](wiki/guides/plugins/perseus.md) | Find a Greek or Latin work in Perseus or Scaife and retrieve a passage. |
| [PHI Greek Inscriptions](wiki/guides/plugins/phi-greek-inscriptions.md) | Search Greek inscriptions by wording or published reference. |
| [PyAegean](wiki/guides/plugins/pyaegean.md) | Search Aegean signs and inscriptions and explore Greek corpora. |
| [Vesuvius Radar](wiki/guides/plugins/vesuvius-radar.md) | Track publications and project updates about the Herculaneum scrolls. |

### Christian literature and patristics

| Plugin | Use it to |
|---|---|
| [Early Church Fathers](wiki/guides/plugins/early-church-fathers.md) | Locate patristic passages and references to biblical verses. |
| [Royal Archives](wiki/guides/plugins/royal-archives.md) | Read Orthodox scriptural texts and consult patristic commentary. |

### Arabic and Islamic studies

| Plugin | Use it to |
|---|---|
| [Mutqin](wiki/guides/plugins/mutqin.md) | Compare Quranic readings, look up hadith and inspect word roots. |
| [Shamela](wiki/guides/plugins/shamela.md) | Find passages and citations in classical Islamic books. |
| [Tafsir](wiki/guides/plugins/tafsir.md) | Compare commentaries on a Quranic verse across sources. |

### Manuscripts and digital editions

| Plugin | Use it to |
|---|---|
| [Apud](wiki/guides/plugins/apud.md) | Inspect a page region and anchor a transcription to its IIIF coordinates. |
| [IIIF MCP](wiki/guides/plugins/iiif-mcp.md) | Inspect manifests, canvases and image services from digital collections. |

### Corpus linguistics and comparative philology

| Plugin | Use it to |
|---|---|
| [Context-Fabric](wiki/guides/plugins/context-fabric.md) | Query morphology, syntax and annotations in Text-Fabric corpora, including BHSA, CUC, TLHdig and Greek collections. |
| [ontoTF](wiki/guides/plugins/ontotf.md) | Map grammatical categories across corpora before comparing their annotations. |

Some plugins include **scholarly skills** with guidance on interpreting annotations, citing sources and reproducing queries.

The [resource catalog](wiki/guides/resources.md) is generated from Agora's canonical registry and lists currently registered corpora and collections. Corpus data are acquired lazily, so installing Context-Fabric does not download the whole catalog.

Context-Fabric also accepts [user-supplied native TF corpora and feature modules](wiki/guides/context-fabric-local-import.md) through `install_local_corpus`, without adding them to the canonical catalog.

## Installation

Agora currently targets **Claude Code** and **ChatGPT/Codex**. You only need to install the plugins relevant to your research.

### Claude Code

For example, to work with a local corpus and look up classical passages:

```text
/plugin marketplace add alexsosn/Agora
/plugin install context-fabric@agora
/plugin install perseus@agora
/reload-plugins
```

For another plugin, use the installation command on its linked page above.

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

Use the plugin ID from its guide in place of `context-fabric`. For example, install `ugarit-ocr@agora` after completing [local setup](wiki/guides/source-mcp-setup.md#ugarit-ocr).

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
