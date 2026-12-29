from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_SRC = ROOT / "plugins" / "context-fabric" / "src"
if str(PLUGIN_SRC) not in sys.path:
    sys.path.insert(0, str(PLUGIN_SRC))

from agora_context_fabric.catalog import Catalog, ResourceSpec
from agora_context_fabric.gitstore import GitStore
from agora_context_fabric.resolver import PreparedCorpus
from agora_context_fabric.service import ContextFabricService


class ExplicitServiceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = GitStore(Path(tmp.name), min_free_bytes=0)
        revision = "a" * 40
        self.source = self.store.snapshots_dir / "cuc" / revision / "corpora" / "tf" / "0.2.8"
        self.source.mkdir(parents=True)
        (self.source / "otype.tf").write_text("native")
        self.prepared = PreparedCorpus("cuc", None, "cuc@0.2.8", "tf/0.2.8",
                                       self.source, "0.2.8", revision)
        self.resolver = Mock(store=self.store)
        self.resolver.prepare_with_modules.return_value = self.prepared
        self.loader = Mock()
        self.loader.load.return_value = {"name": self.prepared.logical_name}
        self.compiler = Mock()
        self.compiler.run.side_effect = lambda **kw: kw["artifact_path"].write_bytes(b"opaque")
        self.fabric = Mock()
        self.fabric.return_value.openMapped.side_effect = lambda path: Path(path).read_bytes() == b"opaque"
        self.patch = patch.dict(sys.modules, {"cfabric": Mock(Fabric=self.fabric)})
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.service = ContextFabricService(
            Catalog([ResourceSpec(id="cuc", name="CUC fixture", plugin="context-fabric",
                                  provider="context-fabric", kind="corpus",
                                  repository="unused/cuc", languages=("ugaritic",),
                                  disciplines=("testing",))]),
            self.resolver, self.loader, cold_compiler=self.compiler,
            explicit_engine_version="0.6.0",
        )
        self.addCleanup(self.service.unload, self.prepared.logical_name)

    def test_public_loader_receives_explicit_artifact_and_selected_features(self):
        with patch("agora_context_fabric.cfm_compat.restore_compiled_section_index") as legacy:
            self.service.load("cuc", features=["sign"])
            first = self.loader.load.call_args.kwargs
            self.assertEqual(first["features"], ["sign"])
            self.assertTrue(first["compiled_path"].is_file())
            self.service.load("cuc", features=["usign"])
            second = self.loader.load.call_args.kwargs
            self.assertEqual(second["compiled_path"], first["compiled_path"])
            self.assertEqual(second["features"], ["usign"])
            legacy.assert_not_called()
        self.assertEqual(self.compiler.run.call_count, 1)
        self.assertIsNone(self.compiler.run.call_args.kwargs["features"])
        self.assertEqual(self.store.remove_cache_object(self.source)["skipped_in_use"], 1)
        self.assertTrue(self.service.unload(self.prepared.logical_name)["was_loaded"])
        self.assertEqual(self.store.remove_cache_object(self.source)["removed_entries"], 1)

    def test_failed_explicit_open_preserves_existing_lease_without_fallback(self):
        self.service.load("cuc")
        self.loader.load.side_effect = RuntimeError("open failed")
        with self.assertRaisesRegex(RuntimeError, "open failed"):
            self.service.load("cuc", features=["bad"])
        self.assertEqual(self.loader.load.call_count, 2)
        self.assertIn("compiled_path", self.loader.load.call_args.kwargs)
        self.loader.unload.assert_not_called()
        self.assertEqual(self.store.remove_cache_object(self.source)["skipped_in_use"], 1)
        self.assertEqual(self.service.cache_status()["active_loads"], [])
        self.assertEqual(self.compiler.run.call_count, 1)

    def test_invalid_artifact_does_not_invoke_loader_or_leave_lease(self):
        self.compiler.run.side_effect = lambda **kw: kw["artifact_path"].write_bytes(b"bad")
        with self.assertRaisesRegex(RuntimeError, "rejected explicit"):
            self.service.load("cuc")
        self.loader.load.assert_not_called()
        self.assertEqual(self.service.cache_status()["active_loads"], [])
        self.assertEqual(self.store.remove_cache_object(self.source)["removed_entries"], 1)


if __name__ == "__main__":
    unittest.main()
