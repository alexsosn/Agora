# First success: map an ontology category to a corpus

Use the prospective Agora marketplace to install both `ontotf@agora` and `context-fabric@agora` on a supported local host. The generated ontoTF paths are experimental pending their own live smoke. The currently published Agora 1.0 release does not include ontoTF.

## Try this request

> Use ontoTF to find the native selectors for OLiA Noun in ExtraBiblical TF 0.2. Report the exact returned evidence and version. If Context-Fabric exposes the same source, show a small native search using the reviewed common-noun selector.

## Check the result

- Begin with `ontotf_list_corpora` and `ontotf_find_by_target` with target `http://purl.org/olia/olia.owl#Noun`, corpus `extrabiblical`, version `0.2`, kind `value`.
- Check the returned native selector and evidence before using Context-Fabric. The known source is ETCBC/extrabiblical at `9a56288e6777bad6328856acf055c780e65dd5d9`. For a cold cache, call `prepare_corpus(resource_id="extrabiblical", version="0.2", source_mode="require-fresh")` first; verify the returned revision equals the mapping evidence. Explicit `source_revision` selects an already cached revision. Once prepared, load with that exact revision and `source_mode="offline"`, inspect the schema, and run a bounded native search. Do not equate corpus IDs or versions solely by label.
- For a source/version mismatch or missing mapping, report the limitation; do not silently substitute another corpus or claim a zero count.

This checks mapping discovery and a bounded corpus query, not exhaustive ontology coverage or cross-corpus individual identity. See the [upstream skill](https://github.com/alexsosn/ontoTF/blob/51f18f30efaf5479e0db2bb3d7d494754d31f9e6/skills/ontotf-mapping/SKILL.md) for domain guidance, the [Context-Fabric first-success guide](context-fabric.md) for querying, and the [compatibility page](../compatibility.md) for integration evidence.
