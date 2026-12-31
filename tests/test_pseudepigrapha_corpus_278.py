"""#278 RED: the discoverable Pseudepigrapha prebuilt corpus uses a published release.

Separate from the Python converter/materializer contract and legacy v0.1 scope.
"""
from __future__ import annotations

import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CORPUS_ID = "pseudepigrapha"


class PseudepigraphaCorpusMigration278Tests(unittest.TestCase):
    def test_current_default_is_exact_released_data_not_converter(self):
        doc = yaml.safe_load((ROOT / "registry/resources.yaml").read_text())
        row = next(r for r in doc["resources"] if r["id"] == CORPUS_ID)
        self.assertEqual(row["kind"], "corpus")
        self.assertEqual(row["plugin"], "context-fabric")
        self.assertEqual(row["upstream"]["repository"], "alexsosn/Pseudepigrapha-TF")
        self.assertRegex(row["upstream"]["ref"], r"^[0-9a-f]{40}$")
        self.assertEqual(row["acquisition"]["strategy"], "github-release-archive")
        self.assertTrue(row["acquisition"]["lazy"])
        archive = row["acquisition"]["archive"]
        self.assertRegex(archive["sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual(archive["asset_name"], f"tf-{archive['version']}.zip")
        self.assertEqual(row["licenses"]["data"], "CC-BY-4.0")
        self.assertEqual(row["licenses"]["redistribution"], "permitted")
        self.assertEqual(row["licenses"]["evidence"]["status"], "resolved")
        license_sources = " ".join(row["licenses"]["evidence"]["sources"])
        self.assertRegex(license_sources, r"/blob/v\d+\.\d+\.\d+/DATA_LICENSE\.md")
        self.assertIn("c939dcbacad78c5d18d2c4282cad23c47e19ac07", license_sources)
        self.assertIn("/releases/tag/v", row["source_snapshot"]["source"])
        self.assertIn("source_ref", " ".join(row["verification"]["notes"]))
        materializers = yaml.safe_load((ROOT / "registry/materializers.yaml").read_text())
        installer = next(x for x in materializers["plugins"] if x["id"] == "pseudepigrapha-tf")
        self.assertRegex(installer["ref"], r"^[0-9a-f]{40}$")
        self.assertNotIn("materializer", row)

    def test_packaged_catalog_preserves_exact_pinned_asset(self):
        from scripts.generate_context_fabric_catalog import build_catalog_document
        catalog = build_catalog_document(ROOT)
        packaged = yaml.safe_load((ROOT / "plugins/context-fabric/resources/catalog.yaml").read_text())
        self.assertEqual(catalog, packaged)
        frozen = yaml.safe_load((ROOT / "registry/v0.1.yaml").read_text())
        self.assertNotIn(CORPUS_ID, frozen["required_resources"])

    def test_native_consumer_requires_real_download_and_offline_reopen(self):
        smoke = (ROOT / "scripts/smoke_pseudepigrapha_release_226.py").read_text()
        workflow = (ROOT / ".github/workflows/pseudepigrapha-registered-corpus.yml").read_text()
        self.assertIn('assert prepared["source_revision"] == ASSET_SHA', smoke)
        self.assertIn('source_mode="require-fresh"', smoke)
        self.assertIn('source_mode="offline"', smoke)
        self.assertIn('"1En__Ethiopic"', smoke)
        self.assertIn("witness", smoke)
        self.assertIn("generated_translation", smoke)
        self.assertIn("persist-credentials: false", workflow)
        self.assertIn("smoke_pseudepigrapha_release_226.py", workflow)


if __name__ == "__main__":
    unittest.main()
