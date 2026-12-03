# Context-Fabric

Load, inspect, and query Text-Fabric-format corpora through Context-Fabric MCP.

## Use this plugin for

- **Corpus discovery** (`corpus-discovery`)
- **Corpus acquisition** (`corpus-acquisition`)
- **Corpus loading** (`corpus-loading`)
- **Structured search** (`structured-search`)
- **Feature inspection** (`feature-inspection`)

## Access and resources

Browse the [generated scholarly resource catalog](../resources.md) for registered corpora and collections. Resources are selected lazily; installing the plugin does not download the full catalog. Use `install_local_corpus` for [user-supplied native TF corpora and feature modules](../context-fabric-local-import.md).

## What connects or runs

Agora bundles resource discovery and lazy acquisition around cfabric-mcp 0.1.9 with the Context-Fabric 0.5.8 Python engine; corpora remain external and are materialized only when selected.

## Local and remote behavior

Runtime mode: `local`.
Data mode: `local`.
Runtime type: `python`.

## Prerequisites

Use the [installation guide](../installation.md) for current host prerequisites and supported installation paths. Keep client/platform support decisions separate from the plugin's scholarly capabilities; consult the [compatibility guide](../compatibility.md).

## Install

Install `context-fabric@agora` through a supported Agora host. Follow the [short installation path](../installation.md) rather than copying host UI steps from this page.

## First success

> Using BHSA, inspect the available word features, then find a small set of occurrences of the lexeme MLK and report the exact features used.

Follow the [first-success walkthrough](../first-success/context-fabric.md) for a short post-installation workflow, expected success signal, and interpretation limits.

## Typical research tasks

Before constructing a corpus query, inspect the selected schema and annotation. Agent-side workflow guidance lives in the [generic Context-Fabric research skill](../../../plugins/context-fabric/skills/context-fabric-research/SKILL.md); resource-specific BHSA, Ugaritic, Hittite, and Greek-collection skills remain alongside it.

See the [human scholarly guidance](../scholarly-guidance.md) for direct links to source-specific research-method sections maintained with the agent skills.

Canonical capabilities:

- **Corpus discovery** (`corpus-discovery`)
- **Corpus acquisition** (`corpus-acquisition`)
- **Corpus loading** (`corpus-loading`)
- **Structured search** (`structured-search`)
- **Feature inspection** (`feature-inspection`)

## Published Online Critical Pseudepigrapha (Pseudepigrapha-TF)

The registered `pseudepigrapha` corpus is the native Text-Fabric **1.1** dataset from [Pseudepigrapha-TF v1.1.0](https://github.com/alexsosn/Pseudepigrapha-TF/releases/tag/v1.1.0). Agora fetches only checksum-pinned `tf-1.1.zip` (9.63 MB), installs source features lazily and permits later offline reload. No OCP clone or converter execution is needed; the `pseudepigrapha-tf` materializer remains separately available for explicit source rebuilding. The pinned archive can be used offline after a successful download and retained cache. The canonical resource remains **community** in Agora's registry. A bounded [v1.1 registered-consumer CI smoke](https://github.com/alexsosn/Agora/actions/runs/38258712121) passed pinned release acquisition, representative passage/apparatus/translation queries and network-denied offline reload. This does not establish actual-client researcher end-to-end compatibility or certify scholarly data quality.

Use `describe_available_corpus(resource_id="pseudepigrapha")`, then `prepare_corpus(resource_id="pseudepigrapha")` and `load_corpus(resource_id="pseudepigrapha", features=["source_ref", "version_id", "version_kind", "reading_of", "witness", "is_primary", "translation_of", "translation_unit_of"])`. Look up `("1En__Ethiopic", "1", "2")` as a source-version-qualified section and inspect the literal `source_ref`. Multiple source versions are not automatically aligned; omitted and unattested witnesses are distinct. OCP-generated English/French translations use `version_kind=generated_translation` and explicit translation links. They are **not historical manuscript witnesses**.

Data rights are **CC BY 4.0** for the pinned OCP text/TEI scope, requiring OCP's general citation and per-work/editor attribution. The OCP application has GPL-3.0 terms and the converter is MIT; neither replaces corpus text rights. See the pinned [data licence and provenance](https://github.com/alexsosn/Pseudepigrapha-TF/blob/v1.1.0/DATA_LICENSE.md) and [feature reference](https://github.com/alexsosn/Pseudepigrapha-TF/blob/v1.1.0/docs/features/0_home.md).

## Released Assyrian royal inscriptions (ORACC-TF)

The registered `assyrian-royal-inscriptions` corpus is the pinned RIAO+RINAP dataset from [ORACC-TF v1.0.0](https://github.com/alexsosn/ORACC-TF/releases/tag/v1.0.0). Agora downloads only the published standalone ZIP (41.3 MB), verifies its exact SHA-256 against the registry, validates native TF feature data and pins the bundled provenance manifest by the verified archive digest, then prepares an evictable managed snapshot. **No clone of the multi-GB builder repository and no converter execution are required.** Use:

```text
describe_available_corpus(resource_id="assyrian-royal-inscriptions")
prepare_corpus(resource_id="assyrian-royal-inscriptions")
load_corpus(resource_id="assyrian-royal-inscriptions", features=["document_key", "line", "form", "utf8", "cf", "gw", "translation_text", "translation_line", "synthetic"])
```

Once the exact asset has been prepared, `source_mode="offline"` allows repeat prepare/load without another download, provided the managed cache has not been pruned or altered. A `source_revision` for this acquisition is the **64-hex archive SHA-256** rather than a 40-hex Git commit; `acquisition.archive` metadata in resource discovery records the pinned release asset identity; the upstream Git tag target is recorded separately as `source.configured_ref`. The bundled ZIP's standalone Text-Fabric **web app and researcher manual** are upstream assets, not installed/executed through Agora's data-only MCP loader.

For research, select documents using the **qualified** `document_key` (e.g. `riao/ria1:Q001801`), not a bare Q-number. Sign-level `synthetic=1` nodes are empty technical anchors rather than written signs. Official TEI running translations have incomplete coverage, especially for `rinap5p1`; aligned TEI units may themselves contain untranslated editorial placeholders. See the [upstream query guide](https://github.com/alexsosn/ORACC-TF/blob/v1.0.0/docs/reference/query-guide.md) and [limitations](https://github.com/alexsosn/ORACC-TF/blob/v1.0.0/docs/reference/known-issues.md).

Rights remain **component-specific**: some ORACC corpusjson metadata state CC0 where the project/edition asserts CC BY-SA 3.0, and the official TEI translations require separate attribution/terms. The converter's MIT licence does not relicense the textual data; consult the [source licence scope](https://github.com/alexsosn/ORACC-TF/blob/v1.0.0/LICENSE_SCOPE.md).

## Registered BHSA cantillation module

The optional `bhsa-cantillation-trees` feature module attaches verse-level cantillation annotations to the **existing BHSA 2021** parent. It is not a separate corpus and does not require another BHSA download. Inspect `describe_available_corpus(resource_id="bhsa")`, then use the same parent and module selection for both preparation and load:

```text
prepare_corpus(resource_id="bhsa", version="2021", modules=["bhsa-cantillation-trees"])
load_corpus(resource_id="bhsa", version="2021", modules=["bhsa-cantillation-trees"], features=["g_cons", "cantillation_system", "cantillation_depth", "cantillation_alignment"])
```

Inspect the loaded schema and actual feature values before interpreting them. The live 10 October 2026 acceptance verified BHSA Genesis 1:1 words and cantillation `system=prose`, `depth=2`, and `alignment=exact` on BHSA verse node `1414389`; these are representative checks, **not** an audit of all verse alignments. The module's `sources.json` records the BHSA source commit `4db00e2157915495e1a4d3d57e41223df24775da`; the tested module source revision is `445413fa5267b5c1c637d523f07f8a4cf0b3dded`. Agora now pins the module to [v0.1.0](https://github.com/alexsosn/BHSA-cantillation-trees/releases/tag/v0.1.0). Selecting this module requires its exact parent revision independently of the default BHSA revision. Check the resolved parent and module `source_revision` values before comparing node IDs or feature values.

The BHSA parent corpus is listed under **CC BY-NC 4.0** in Agora, while the cantillation feature files declare **CC BY 4.0** and cite MorphHB provenance. Preserve attribution, source revisions, and the rights of *each* layer; loading the module does not relax the BHSA noncommercial restriction. The acceptance workflow downloads source data into runner-local caches and does not distribute converted corpora.

## Optional BHSA–Aleppo word alignment

The module `bhsa-aleppo-alignment` adds the original upstream integer node feature `aleppo` to BHSA 2021. It refers to word IDs in the separately selectable Aleppo 1.0 corpus, pinned to `db38ddc918fd5d6e47a118f24545bd925975a597`. The optional module selects BHSA at its reviewed parent commit `4db00e2157915495e1a4d3d57e41223df24775da`; ordinary BHSA selection remains independent. It does not add Aleppo readings or morphology directly to BHSA nodes. Prepare and load both resources with their own logical names:

```text
prepare_corpus(resource_id="bhsa", version="2021", modules=["bhsa-aleppo-alignment"])
load_corpus(resource_id="bhsa", version="2021", modules=["bhsa-aleppo-alignment"], features=["aleppo", "g_cons", "g_word_utf8", "qere_utf8"])
prepare_corpus(resource_id="aleppo")
load_corpus(resource_id="aleppo", features=["bhsa", "bhsa_seg", "g_word_norm", "g_cons", "qere_norm", "aleppo_extant"])
```

For example, locate Ruth 1:7 in the Aleppo corpus, confirm that `aleppo_extant=1` on the verse, then follow each word's `bhsa` value to the BHSA logical corpus. Compare Aleppo `g_word_norm` with BHSA `g_word_utf8`; the upstream README illustrates differences in meteg, dagesh and plene spelling in this verse. Normalize the precomposed Hebrew shin/sin forms (U+FB2A/U+FB2B) to shin plus the appropriate combining dot before comparison. Compare consonants separately using `g_cons`, and compare qere separately using the corresponding qere features. Do not silently conflate pointed ketiv with qere or classify all Unicode differences as manuscript variants.

The inverse feature has 30 absent BHSA slots; the forward feature has one absent Aleppo slot. Two Aleppo words (215227 and 215228) map to BHSA 215256; the reverse points to 215227 only. For all candidates use the forward feature, not just the inverse. Use mapped word IDs rather than verse-number equality because upstream documents 118 versification differences. `aleppo_extant=1` includes partly extant verses; a word in such a verse is not necessarily attested in the surviving codex. The edition supplies lost passages from other Tiberian manuscripts. Do not transfer BHSA linguistic annotations as though they describe a distinct Aleppo reading.

The mapping and Aleppo edition are **CC BY-SA 4.0**, attributed to מקרא על פי המסורה (Hebrew Wikisource); BHSA retains its own **CC BY-NC 4.0** terms. Record both loaded source revisions and feature names. See the [pinned upstream documentation](https://github.com/MartijnNaaijer/aleppo/blob/db38ddc918fd5d6e47a118f24545bd925975a597/README.md). The [25 November 2026 pinned-data consumer check](https://github.com/alexsosn/Agora/actions/runs/45517352501) verified both mapping directions, the missing and non-bijective mappings, the unchanged BHSA warp features, and a warm offline overlay reload. Registry verification remains community; a separate autonomous agent/client journey and exhaustive versification audit are not established by this check.

## Important limitations

A plugin-level verification result does not promote every corpus or annotation layer. Use the resource catalog and compatibility evidence for the specific resource/path.

For the PTHU Greek collection, members marked `context-fabric/duplicate-structure-levels` are intentionally blocked. A direct Context-Fabric 0.5.8 probe read the opening words of **Argonautica**, but also confirmed that its duplicated `card` hierarchy is unresolved; this does not establish load or navigation behavior for the other flagged works. See [safe recovery for a blocked Greek member](../troubleshooting.md#greek-collection-member-is-blocked-by-duplicate-structure-levels), including when passage retrieval through Perseus may be suitable. Do not interpret the collection-level status as proof of each member's structural reliability.

Registered plugin-level advisories:

- `context-fabric/cuc-text-format-discovery` — cfabric-mcp 0.1.9 discovers text representations from paired fmt metadata and can report none for CUC even though its sign and usign features expose Latin and Ugaritic forms.

## Disk, memory, and network

The canonical runtime and data mode are local; disk and memory use depend on the selected corpus and cache state. Historical load observations live in the resource catalog. First acquisition normally needs network access to the registered upstream source (Git metadata or a checksum-pinned GitHub Release ZIP), unless the exact required snapshots are already resident for offline use. For an unfamiliar resource, use `describe_available_corpus` → `prepare_corpus` → `load_corpus`, and inspect the [cache and cold-load guide](../context-fabric-cache.md) before an expensive load.

## Provenance and licensing

The plugin registry records:

- `software`: `upstream`
- `data`: `resource-specific`

These fields describe the plugin/software/service boundary. Corpus, edition, annotation, or hosted-data rights can remain resource- or upstream-specific.

## Troubleshooting

Start from [symptom-based troubleshooting](../troubleshooting.md), with [compatibility and known limitations](../compatibility.md#current-upstream-limitations) for client and upstream boundaries.

If a corpus load stalls, see [cold-load recovery](../troubleshooting.md#corpus-acquisition-or-compilation-appears-stuck); for result interpretation, see the [search count and result cache](../troubleshooting.md#search-count-stops-at-10000) and [CUC text-format discovery](../troubleshooting.md#cuc-text-formats-appear-missing).

## Upstream

- Repository: https://github.com/Context-Fabric/context-fabric
- Homepage/docs: https://context-fabric.ai/
