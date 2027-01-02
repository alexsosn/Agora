"""Snapshot export must download only the selected files, and not one by one."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_SRC = ROOT / "plugins" / "context-fabric" / "src"
if str(PLUGIN_SRC) not in sys.path:
    sys.path.insert(0, str(PLUGIN_SRC))

from agora_context_fabric.gitstore import _core
from agora_context_fabric.gitstore._core import GitStore as BaseGitStore
from agora_context_fabric.gitstore_long_ops import GitStore as LongOpsGitStore

CORPUS_FILES = 12
UNRELATED_FILES = 30


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, text=True, stdout=subprocess.PIPE
    ).stdout.strip()


class SnapshotBatchedFetchTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "source"
        tf = self.source / "tf" / "1.0"
        tf.mkdir(parents=True)
        (tf / "otype.tf").write_text("@node\n", encoding="utf-8")
        for number in range(CORPUS_FILES):
            (tf / f"f{number}.tf").write_text(f"corpus {number}\n", encoding="utf-8")
        for number in range(UNRELATED_FILES):
            (self.source / f"other{number}.txt").write_text(f"other {number}\n", encoding="utf-8")
        _git(self.source, "init", "-q", "-b", "main")
        _git(self.source, "config", "user.email", "tests@example.invalid")
        _git(self.source, "config", "user.name", "Agora Tests")
        # Serve a real partial clone, as GitHub does.
        _git(self.source, "config", "uploadpack.allowFilter", "true")
        _git(self.source, "config", "uploadpack.allowAnySHA1InWant", "true")
        _git(self.source, "add", "-A")
        _git(self.source, "commit", "-qm", "corpus")
        self.revision = _git(self.source, "rev-parse", "HEAD")

    def _export(self, store_type, relative: str) -> tuple[Path, int]:
        store = store_type(self.root / f"cache-{store_type.__module__}", min_free_bytes=0)
        repo = store.ensure_metadata(self.source.as_uri(), cache_key="fixture")
        trace = self.root / f"{store_type.__module__}.trace"
        with patch.dict(os.environ, {"GIT_TRACE": str(trace)}):
            snapshot = store.materialize(repo, relative, self.revision)
        fetches = trace.read_text(encoding="utf-8").count("built-in: git fetch")
        return snapshot, fetches

    def test_corpus_files_arrive_in_one_batch(self) -> None:
        for store_type in (BaseGitStore, LongOpsGitStore):
            with self.subTest(store=store_type.__module__):
                snapshot, fetches = self._export(store_type, "tf/1.0")
                self.assertEqual(len(list(snapshot.iterdir())), CORPUS_FILES + 1)
                self.assertEqual(
                    (snapshot / "f3.tf").read_text(encoding="utf-8"), "corpus 3\n"
                )
                # One fetch for commit metadata, one for the corpus files.
                self.assertLessEqual(fetches, 2)

    def test_large_trees_are_split_and_the_repository_root_works(self) -> None:
        (self.source / "otype.tf").write_text("@node\n", encoding="utf-8")
        _git(self.source, "add", "-A")
        _git(self.source, "commit", "-qm", "root corpus")
        self.revision = _git(self.source, "rev-parse", "HEAD")
        with patch.object(_core, "_BLOB_FETCH_BATCH", 20):
            snapshot, fetches = self._export(LongOpsGitStore, ".")
        self.assertEqual(
            (snapshot / "other7.txt").read_text(encoding="utf-8"), "other 7\n"
        )
        self.assertTrue((snapshot / "tf" / "1.0" / "f3.tf").is_file())
        # 43 distinct files: metadata plus three batches.
        self.assertLessEqual(fetches, 4)


if __name__ == "__main__":
    unittest.main()
