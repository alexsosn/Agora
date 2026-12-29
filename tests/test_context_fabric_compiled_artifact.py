from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_SRC = ROOT / "plugins" / "context-fabric" / "src"
if str(PLUGIN_SRC) not in sys.path:
    sys.path.insert(0, str(PLUGIN_SRC))

from agora_context_fabric.compiled_artifact import ensure_compiled_artifact
from agora_context_fabric.gitstore import GitStore
from agora_context_fabric.resolver import PreparedCorpus


class CompiledArtifactTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = GitStore(Path(self.temp.name), min_free_bytes=0)
        revision = "a" * 40
        self.source = self.store.snapshots_dir / "cuc" / revision / "corpora" / "tf" / "0.2.8"
        self.source.mkdir(parents=True)
        (self.source / "otype.tf").write_text("native")
        self.prepared = PreparedCorpus("cuc", None, "cuc@0.2.8", "tf/0.2.8",
                                       self.source, "0.2.8", revision)
        self.lease = self.store.acquire_cache_lease(self.source)
        self.addCleanup(self.lease.release)
        self.compiles = 0

    def compile(self, path):
        self.compiles += 1
        path.write_bytes(b"opaque")

    def validate(self, path):
        if path.read_bytes() != b"opaque":
            raise ValueError("engine rejected artifact")

    def ensure(self, **kwargs):
        options = dict(lease=self.lease, engine_version="0.6.0",
                       compile_artifact=self.compile, validate_artifact=self.validate)
        options.update(kwargs)
        return ensure_compiled_artifact(self.store, self.prepared, **options)

    def test_reuse_and_existing_eviction(self):
        artifact = self.ensure()
        self.assertEqual(self.ensure(), artifact)
        self.assertEqual(self.compiles, 1)
        self.assertGreaterEqual(self.store.cache_status()["indexed_cache_bytes"], 12)
        self.assertEqual(self.store.remove_cache_object(self.source)["skipped_in_use"], 1)
        self.assertTrue(artifact.is_file())
        self.lease.release()
        self.assertEqual(self.store.remove_cache_object(self.source)["removed_entries"], 1)
        self.assertFalse(artifact.exists())

    def test_failed_validation_never_publishes(self):
        def bad_compile(path):
            path.write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "engine rejected"):
            self.ensure(compile_artifact=bad_compile)
        self.assertFalse((self.source / ".agora-compiled").exists())
        self.assertEqual(list(self.store.tmp_dir.glob("compiled-*")), [])

    def test_cancelled_compile_does_not_publish(self):
        with self.assertRaisesRegex(RuntimeError, "cancelled"):
            self.ensure(cancelled=lambda: self.compiles > 0)
        self.assertFalse((self.source / ".agora-compiled").exists())

    def test_corrupt_published_object_never_overwritten(self):
        artifact = self.ensure()
        artifact.write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "engine rejected"):
            self.ensure()
        self.assertEqual(self.compiles, 1)
        self.assertEqual(artifact.read_bytes(), b"bad")


if __name__ == "__main__":
    unittest.main()
