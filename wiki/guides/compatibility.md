# Client and platform compatibility evidence

## Can I use this plugin?

The canonical Agora registry records **client-specific generated MCP integration evidence** for these Claude Code and Codex configurations. A path is called verified only after a bounded representative operation succeeds through its generated configuration and transport; community status is not equivalent to that observation. The verification harness **does not launch the Claude Code or Codex application executable**; a supported path still depends on the actual client, installed dependencies, and access to its provider or corpus.

| Plugin | Claude Code | Codex | Check before relying on the result |
|---|---|---|---|
| Context-Fabric | Verified path (stdio) | Verified path (stdio) | Corpora are acquired separately. Search result pagination can be truncated and CUC text-format discovery can omit sign features. |
| Perseus | Verified path (stdio) | Verified path (stdio) | Passage retrieval and Scaife discovery work through a different path than unreliable legacy CTS metadata/navigation. |
| Sefaria Developers | Local stdio | Local stdio | Public API discovery over HTTP. Personal keys require a local OS credential store. |
| Sefaria | Verified path (direct HTTP) | Verified path (stdio via HTTP proxy) | Duplicate version-indexed search references must not be counted as independent occurrences. |
| SEDRA | Verified path (stdio) | Verified path (stdio) | A successful integration check is not a guarantee of remote service availability or a unique Syriac analysis. |
| CAL-MCP | **Community** (generated stdio startup and discovery) | **Verified** (generated stdio, one `found` lexicon lookup) | Agora observed one Codex lookup with CAL provenance using the [pinned release](plugins/cal.md#important-limitations). |
| ontoTF | **Experimental** (stdio, live check passed) | **Experimental** (stdio, live check passed) | A missing mapping does not mean that the category is absent from the corpus. |
| SIMTHO-MCP | **Community** (generated stdio launch) | **Verified** (generated stdio, one `simtho_search`) | Agora observed one Codex search using the [pinned release](plugins/simtho.md#important-limitations). |

**ChatGPT web / managed workspaces.** Imported MCP plugins can be labeled **Desktop only**. A Desktop-only plugin **cannot run in ChatGPT web**. Marketplace availability and supported surfaces also depend on the user's **plan** and **workspace** settings and rollout. The Codex generated-path checks above do not establish a ChatGPT web execution path. See the [installation guide](installation.md#chatgpt--managed-codex-workspace-import).

**Platform bounds.** The measured **startup-only** matrix covers the Agora-owned local runtimes **Context-Fabric and SEDRA** on **Linux x86_64**, **Intel macOS x86_64**, and **Windows x86_64**. The matrix does not certify complete corpus acquisition or the native client application on those platforms. It has no **Apple Silicon** or ARM coverage; it also does not claim that hosted Sefaria or upstream Perseus were independently tested across those OS cells.

For a specific failure or unreliable result, consult [current upstream limitations](#current-upstream-limitations) and [troubleshooting by symptom](troubleshooting.md). Keep **provider/service health**, **plugin/client integration evidence**, **individual resource/data status**, and **scholarly suitability** separate when deciding whether a result is usable. The exact check IDs, evidence levels, and transport distinctions follow below.

Agora records compatibility as executable evidence, not as a blanket claim that every plugin works through every client on every operating system. The canonical check definitions are in `registry/verification-checks.yaml`; current workflow runs and their JSON artifacts are the mutable observations.

## What the evidence means

There are three materially different levels of evidence in this repository:

- **Representative-operation path evidence** drives the exact generated client MCP configuration through Agora's generic MCP harness, initializes MCP, enumerates the expected tools, and executes one bounded representative operation. The current harness does **not** launch the Claude Code or Codex application executable itself; it verifies the generated client configuration and transport path that those clients consume.
- **Startup-only platform evidence** drives an Agora-owned local runtime through generated launch metadata, initializes MCP, and enumerates tools, but deliberately skips corpus acquisition and remote scholarly-service calls. These checks are live runtime observations at `community` evidence strength, not substitutes for representative-operation evidence.
- **Deterministic evidence** validates generated manifest/configuration shape without starting the runtime. A deterministic check alone cannot justify `verified` client status.

A check with `kind: live` means GitHub Actions observed runtime behavior. It does not by itself mean the named client application binary ran, and it does not automatically imply `evidence_level: verified`.

## Generated client paths

| Plugin | Claude generated path | Codex generated path | Current canonical evidence |
|---|---|---|---|
| Context-Fabric | stdio | stdio | Claude `manifest/context-fabric-claude` + `mcp-live/context-fabric-claude`; Codex `mcp-live/context-fabric-codex` |
| Perseus | stdio | stdio | Claude `manifest/perseus-claude` + `mcp-live/perseus-claude`; Codex `mcp-live/perseus-codex` |
| Sefaria Developers | **stdio** | **stdio** | `mcp-live/sefaria-developers-claude` and `mcp-live/sefaria-developers-codex` cover keyless discovery. |
| Sefaria | **direct HTTP** | **stdio-via-HTTP-proxy** | Claude `manifest/sefaria-claude` + `mcp-live/sefaria-claude`; Codex `mcp-live/sefaria-codex` |
| SEDRA | stdio | stdio | Claude `manifest/sedra-claude` + `mcp-live/sedra-claude`; Codex `mcp-live/sedra-codex` |
| CAL-MCP | stdio | stdio | Claude `manifest/cal-claude` (deterministic only); Codex `manifest/cal-codex` + `mcp-live/cal-codex` (one verified lookup). |
| ontoTF | stdio | stdio | Experimental; `mcp-live/ontotf-claude` and `mcp-live/ontotf-codex` both passed with ontoTF 0.2.0rc1 ([run 51831341859](https://github.com/alexsosn/Agora/actions/runs/51831341859)). The registry status has not been promoted. |
| SIMTHO-MCP | stdio | stdio | Claude `manifest/simtho-claude` (deterministic only); Codex `manifest/simtho-codex` + `mcp-live/simtho-codex` (one verified search). |

The Claude Sefaria check connects to the generated direct HTTP endpoint. It does not silently substitute the Codex `stdio-via-http-proxy` bridge. Conversely, the Codex check exercises its generated proxy path.

The original four Claude representative-operation checks were promoted to `verified` after live workflow observations. For the pinned CAL-MCP release, the generated Codex path completed a bounded live lexicon lookup. The generated Claude path initialized and listed tools with 0.4.0. The aggregate CAL plugin status remains `community`, the weakest supported client status. For the pinned SIMTHO-MCP release, the generated Codex path completed one bounded live search; the generated Claude path is covered by deterministic launch checks only, so the aggregate SIMTHO status is also `community`. Provider health is tracked separately.

## Agora-owned local runtime platform startup

Cross-platform startup evidence is intentionally bounded to the two local runtimes whose process/packaging behavior Agora owns directly. It does not turn third-party Perseus or hosted Sefaria into Agora-owned cross-platform runtime obligations.

| Runtime | Linux x86_64 | macOS Intel x86_64 | Windows x86_64 |
|---|---|---|---|
| Context-Fabric | `platform-startup/context-fabric-linux-x86-64` | `platform-startup/context-fabric-macos-x86-64` | `platform-startup/context-fabric-windows-x86-64` |
| SEDRA | `platform-startup/sedra-linux-x86-64` | `platform-startup/sedra-macos-x86-64` | `platform-startup/sedra-windows-x86-64` |

Each platform check carries canonical `platform.os` and `platform.arch` metadata, binds to one exact workflow matrix cell, and the workflow separately asserts `platform.system()` and `platform.machine()` before launch. The macOS evidence is specifically **Intel x86_64**; this table does not claim Apple Silicon coverage.

These platform checks use generated Codex stdio launch metadata only as the packaging/startup vehicle. They are not additional claims that the Codex application itself was executed on those operating systems.

## Current upstream limitations

The registry uses structured `verification.known_issues` entries when a supported provider has a known upstream limitation that changes how a capability should be interpreted. Agora documents and routes around these cases at the integration boundary; it does not reimplement third-party scholarly semantics locally.

| Registry issue | Affected upstream | Current limitation | Safe interpretation |
|---|---|---|---|
| `sefaria/search-version-duplicates` | [Sefaria](plugins/sefaria.md) hosted service | Book search can return more than one indexed-version hit for the same textual reference while MCP result rows omit version identity. | Treat duplicate references as ambiguous search hits, deduplicate references for passage selection, retrieve the text/version, and do not use raw row count as an exact occurrence frequency. [Recovery](troubleshooting.md#sefaria-search-repeats-a-reference) |
| `context-fabric/cuc-text-format-discovery` | [Context-Fabric](plugins/context-fabric.md), Agora pins `cfabric-mcp==0.1.9` | Generic text-format discovery recognizes paired `fmt:*` metadata and can omit CUC's feature-based Latin/Ugaritic representation. | Inspect the CUC `sign` and `usign` features directly; a negative generic-format result does not mean the representations are absent. [Recovery](troubleshooting.md#cuc-text-formats-appear-missing) |
| `perseus/legacy-cts-malformed-navigation` | [Perseus](plugins/perseus.md), through the pinned `perseus-mcp` release | Legacy CTS `GetLabel`/`GetValidReff` calls can return malformed HTML/template content for otherwise valid discovered editions, breaking derived metadata/navigation helpers. | Passage retrieval and Scaife-backed discovery/search remain separate operations. Do not infer or manufacture neighboring references after a malformed CTS navigation response. Agora does not advertise `cts-navigation` as a provider-wide capability while this is unresolved. [Recovery](troubleshooting.md#perseus-passage-works-but-navigation-fails) |

For an observed failure, start from [troubleshooting](installation.md#troubleshooting). For a slow or large Context-Fabric load, use [cache guidance](context-fabric-cache.md) before retrying or deleting local corpus snapshots. Provider-specific notes and safe behavior are linked in the affected-plugin column above.

These entries describe the upstream behavior at the versions listed. Re-check the registered version, hosted service, and current upstream release before removing an advisory or restoring a downgraded capability claim.

## Reading the matrix safely

A green historical workflow run is evidence about that exact Agora revision and dependency snapshot, not a permanent uptime or compatibility guarantee. A provider may later be unavailable, an upstream service may change, or a platform dependency may stop resolving. Consult the current check definition and the latest relevant workflow artifact when current state matters.

Plugin/client integration evidence also remains separate from provider/service health and from resource/data quality. Successful launch or representative lookup does not certify scholarly suitability of a corpus, edition, annotation layer, or remote dataset.
