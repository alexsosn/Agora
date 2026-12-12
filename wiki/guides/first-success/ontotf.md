# First success: map an ontology category to a corpus

## Start after installation

Use the prospective Agora marketplace to install both `ontotf@agora` and `context-fabric@agora` on a supported local host. ontoTF launches over local stdio with `uvx` and Python 3.12. Its generated client paths are **experimental** until their own live smoke is observed. The published Agora 1.0 release does not include ontoTF.

## Try this

> Use ontoTF to find the native selectors for OLiA Noun in ExtraBiblical TF 0.2. Report the exact returned evidence and version. If Context-Fabric exposes the same source, show a small native search using the reviewed common-noun selector.

1. Call `ontotf_list_corpora`, then `ontotf_find_by_target` with target `http://purl.org/olia/olia.owl#Noun`, corpus `extrabiblical`, version `0.2` and kind `value`.
2. Check the returned native selector and its evidence before using Context-Fabric. The known source is ETCBC/extrabiblical at `9a56288e6777bad6328856acf055c780e65dd5d9`.
3. On a cold cache, call `prepare_corpus(resource_id="extrabiblical", version="0.2", source_mode="require-fresh")` and check that the returned revision equals the mapping evidence. An explicit `source_revision` selects an already cached revision.
4. Load that exact revision with `source_mode="offline"`, inspect the schema, and run one bounded native search with the selector.

## What success looks like

ontoTF returns a reviewed mapping for OLiA Noun with a native selector, the corpus version and its source evidence. The Context-Fabric revision matches that evidence, and the bounded search returns a count for the selector on the loaded corpus.

## Interpretation limits

This checks mapping discovery and one bounded corpus query. It does not show exhaustive ontology coverage or cross-corpus identity of individual items. Do not equate corpus IDs or versions by label alone. For a source or version mismatch, or a missing mapping, report the limitation; do not silently substitute another corpus or claim a zero count.

## Next steps

See the [ontoTF plugin page](../plugins/ontotf.md), the [upstream skill](https://github.com/alexsosn/ontoTF/blob/v0.2.0rc1/skills/ontotf-mapping/SKILL.md) for domain guidance, the [Context-Fabric first-success guide](context-fabric.md) for querying, and the [compatibility page](../compatibility.md) for integration evidence.
