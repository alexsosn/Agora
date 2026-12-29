"""Research-only probe of the exact explicit-open API proposal on real CUC."""
from __future__ import annotations

import inspect
import json
import sys
import tempfile
from pathlib import Path
from importlib.metadata import version

from scripts.probe_rust_cfabric_mcp import native_word_ids


def run(corpus: Path) -> dict:
    from cfabric_mcp.corpus_manager import CorpusManager
    from agora_context_fabric.catalog import Catalog
    from agora_context_fabric.cold_compile import ColdCompileSupervisor
    from agora_context_fabric.gitstore import GitStore
    from agora_context_fabric.local_import import LocalCatalog, LocalImports
    from agora_context_fabric.resolver import ContextFabricResolver
    from agora_context_fabric.service import ContextFabricService

    assert "compiled_path" in inspect.signature(CorpusManager.load).parameters
    expected = native_word_ids(corpus / "otype.tf")
    assert len(expected) == 27770
    with tempfile.TemporaryDirectory(prefix="explicit-service-") as tmp:
        root = Path(tmp)
        store = GitStore(root / "cache", min_free_bytes=0)
        local = LocalImports(store)
        parent = local.install(corpus, name="Pinned CUC research copy", version="0.2.8")
        module = root / "synthetic-module"
        module.mkdir()
        node = min(expected)
        (module / "agora_test_label.tf").write_text(
            f"@node\n@valueType=str\n\n{node}\tfixture\n", encoding="utf-8"
        )
        annotation = local.install(
            module, name="Synthetic test annotation", parent=parent["id"],
            parent_version="0.2.8", parent_revision=parent["source_revision"],
        )

        def service(compiler):
            catalog = LocalCatalog(Catalog([]), LocalImports(store))
            resolver = ContextFabricResolver(catalog, store, local_imports=catalog.local)
            manager = CorpusManager()
            return ContextFabricService(
                catalog, resolver, manager, cold_compiler=compiler,
                explicit_engine_version=version("context-fabric"),
            ), manager

        args = dict(modules=[annotation["id"]], source_mode="offline",
                    max_compile_gb=0.5, max_compile_minutes=2)
        first, manager = service(ColdCompileSupervisor())
        result = first.load(parent["id"], features=["agora_test_label"], **args)
        name = result["logical_name"]
        api = manager.get_api(name)
        assert set(api.F.otype.s("word")) == expected
        assert api.F.agora_test_label.v(node) == "fixture"
        # TF selection includes warp and otext-required features implicitly.
        # Compare with the public native selective load on the same overlay.
        from cfabric import Fabric
        native = Fabric(locations=result["path"], silent="deep").load("agora_test_label")
        assert native
        assert set(api.Fall()) == set(native.Fall()), (api.Fall(), native.Fall())
        assert set(api.Eall()) == set(native.Eall())
        del native
        assert result["source_revision"] == parent["source_revision"]
        assert result["modules"][0]["source_revision"] == annotation["source_revision"]
        del api
        assert first.unload(name)["was_loaded"]

        class NoCompile:
            def run(self, **kwargs):
                raise AssertionError("offline reload attempted compilation")

        second, manager = service(NoCompile())
        result = second.load(parent["id"], features=["sign"], **args)
        api = manager.get_api(result["logical_name"])
        assert set(api.F.otype.s("word")) == expected
        assert "sign" in api.Fall()
        assert "agora_test_label" not in api.Fall()
        native = Fabric(locations=result["path"], silent="deep").load("sign")
        assert native
        assert set(api.Fall()) == set(native.Fall()), (api.Fall(), native.Fall())
        assert set(api.Eall()) == set(native.Eall())
        del native
        del api
        assert second.unload(result["logical_name"])["was_loaded"]
        return {"native_word_nodes": len(expected), "synthetic_module_verified": True,
                "selected_features_verified": True, "offline_reuse": True,
                "engine_version": version("context-fabric"),
                "mcp_version": version("cfabric-mcp"),
                "candidate_commit": "30b33a37a802cfe4f06e0642ccfb860daad2c5fc"}


if __name__ == "__main__":
    report = run(Path(sys.argv[1]).resolve())
    Path("rust-explicit-service-probe.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
