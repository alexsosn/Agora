from __future__ import annotations

import json
import sys
import unittest
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_SRC = ROOT / "plugins" / "context-fabric" / "src"
if str(PLUGIN_SRC) not in sys.path:
    sys.path.insert(0, str(PLUGIN_SRC))

from agora_context_fabric.compiled_identity import compiled_identity, require_compiled_identity
from agora_context_fabric.resolver import PreparedCorpus, PreparedFeatureModule


class CompiledIdentityTests(unittest.TestCase):
    def setUp(self):
        first = PreparedFeatureModule("first", "cuc", "owner/first/tf", "tf/0.2.8",
                                      Path("/cache/first"), "b" * 40)
        second = replace(first, resource_id="second", source_revision="c" * 40)
        self.prepared = PreparedCorpus("cuc", None, "cuc@0.2.8", "tf/0.2.8",
                                      Path("/cache/overlay"), "0.2.8", "a" * 40,
                                      (first, second))
        self.receipt = compiled_identity(self.prepared, engine_version="0.6.0")

    def test_roundtrip_and_relocated_cache(self):
        relocated = replace(self.prepared, path=Path("/mnt/bucket/overlay"))
        require_compiled_identity(json.loads(json.dumps(self.receipt)), relocated,
                                  engine_version="0.6.0")

    def test_rejects_different_source_member_version_and_ordered_overlay(self):
        for changed in (
            replace(self.prepared, source_revision="d" * 40),
            replace(self.prepared, member_id="other"),
            replace(self.prepared, version="0.4.0"),
            replace(self.prepared, relative_path="tf/other"),
            replace(self.prepared, modules=()),
            replace(self.prepared, modules=self.prepared.modules[::-1]),
            replace(self.prepared, modules=(replace(self.prepared.modules[0],
                                                    source_revision="e" * 40),
                                            self.prepared.modules[1])),
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                require_compiled_identity(self.receipt, changed, engine_version="0.6.0")

    def test_rejects_runtime_or_receipt_mismatch(self):
        with self.assertRaises(ValueError):
            require_compiled_identity(self.receipt, self.prepared, engine_version="0.6.1")
        for receipt in (None, {}, {**self.receipt, "schema_version": 2},
                        {**self.receipt, "compile_features": "selected"}):
            with self.subTest(receipt=receipt), self.assertRaises(ValueError):
                require_compiled_identity(receipt, self.prepared, engine_version="0.6.0")

    def test_requires_resolved_parent_and_module(self):
        for changed in (
            replace(self.prepared, source_revision=None),
            replace(self.prepared, modules=(replace(self.prepared.modules[0],
                                                    source_revision=None),)),
            replace(self.prepared, modules=(replace(self.prepared.modules[0],
                                                    parent_resource_id="bhsa"),)),
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                compiled_identity(changed, engine_version="0.6.0")


if __name__ == "__main__":
    unittest.main()
