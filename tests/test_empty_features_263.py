"""#263: a release corpus with empty features loads, cold and again from its cache."""
from __future__ import annotations

import hashlib
import importlib.util
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugins/context-fabric/src"))

from agora_context_fabric.cold_compile import ColdCompileSupervisor
from agora_context_fabric.gitstore import GitStore
from agora_context_fabric.release_snapshots import ReleaseSnapshots
from agora_context_fabric.service import ContextFabricService

HAS_CFABRIC = importlib.util.find_spec("cfabric") is not None

FEATURES = {
    "otype.tf": b"@node\n@valueType=str\n\n1-2\tword\n3\tdocument\n",
    "oslots.tf": b"@edge\n\n3\t1-2\n",
    "otext.tf": b"@config\n@sectionTypes=document\n@sectionFeatures=title\n\n",
    "title.tf": b"@node\n@valueType=str\n\n3\tGenesis\n",
    "prefix_utf8.tf": b"@node\n@valueType=str\n\n",
    "heading@en.tf": b"@node\n@valueType=str\n\n",
    "empty_int.tf": b"@node\n@valueType=int\n\n",
    "nonempty.tf": b"@node\n@valueType=str\n\n1\treal\n",
}


class EmptyFeature263Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as bundle:
            for name, payload in FEATURES.items():
                bundle.writestr(name, payload)
        archive = root / "dataset.zip"
        archive.write_bytes(data.getvalue())
        self.store = GitStore(root / "cache", min_free_bytes=0)
        self.snapshots = ReleaseSnapshots(self.store)
        self.identity = {
            "resource_id": "empty-features",
            "repository": "example/empty-features",
            "release_tag": "v1.0.0",
            "version": "1.0",
            "asset_sha256": hashlib.sha256(data.getvalue()).hexdigest(),
        }
        self.prepared = self.snapshots.install(archive, **self.identity)

    @unittest.skipUnless(HAS_CFABRIC, "requires Context-Fabric runtime; exercised in native release consumer CI")
    def test_empty_features_survive_the_first_load_and_an_offline_reload(self):
        from cfabric_mcp.corpus_manager import CorpusManager

        for attempt in ("cold", "warm"):
            with self.subTest(attempt):
                loader = CorpusManager()
                resolver = SimpleNamespace(
                    store=self.store,
                    prepare_with_modules=lambda *args, **kwargs: self.snapshots.prepare(**self.identity),
                )
                service = ContextFabricService(
                    SimpleNamespace(get=lambda name: SimpleNamespace(kind="corpus")),
                    resolver, loader, cold_compiler=ColdCompileSupervisor(poll_interval=0.05),
                )
                service._prepared_dict = lambda *args, **kwargs: {}
                service._managed_collection_resolution = lambda resource: False
                service._annotate_source_provenance = lambda result, *args, **kwargs: result
                # A selective load must also keep navigation by section.
                service.load("empty-features", features=["prefix_utf8", "empty_int", "nonempty"])
                api = loader.get_api("empty-features")
                self.assertIsNone(api.F.prefix_utf8.v(1))
                self.assertIsNone(api.F.empty_int.v(1))
                self.assertEqual(api.F.nonempty.v(1), "real")
                self.assertEqual(api.T.nodeFromSection(("Genesis",)), 3)
                service.unload("empty-features")
        for name, payload in FEATURES.items():
            self.assertEqual((self.prepared.path / name).read_bytes(), payload)

    def test_a_changed_source_is_never_reopened(self):
        (self.prepared.path / "prefix_utf8.tf").write_bytes(b"@node\n\n1\tforgery\n")
        with self.assertRaisesRegex(ValueError, "integrity|mismatch"):
            self.snapshots.prepare(**self.identity)


if __name__ == "__main__":
    unittest.main()
