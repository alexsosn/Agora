from __future__ import annotations

import copy
import shutil
import tempfile
import unittest
from pathlib import Path

import yaml

from scripts.validate_registry import ROOT, validate_registry


class RegistryValidationTests(unittest.TestCase):
    def validate_mutation(self, relative_path: str, mutate):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            shutil.copytree(ROOT / "registry", tmp_root / "registry")
            path = tmp_root / relative_path
            with path.open("r", encoding="utf-8") as fh:
                doc = yaml.safe_load(fh)
            mutate(doc)
            with path.open("w", encoding="utf-8") as fh:
                yaml.safe_dump(doc, fh, sort_keys=False, allow_unicode=True)
            return validate_registry(tmp_root)

    def test_current_registry_is_valid(self):
        self.assertEqual(validate_registry(), [])

    def test_duplicate_plugin_id_is_rejected(self):
        def mutate(doc):
            doc["plugins"].append(copy.deepcopy(doc["plugins"][0]))

        errors = self.validate_mutation("registry/plugins.yaml", mutate)
        self.assertTrue(any("duplicate id 'context-fabric'" in error for error in errors), errors)

    def test_duplicate_materializer_plugin_id_is_rejected(self):
        def mutate(doc):
            # Test a fixed registered ID, regardless of sorted registry order.
            original = next(p for p in doc["plugins"] if p["id"] == "pseudepigrapha-tf")
            doc["plugins"].append(copy.deepcopy(original))

        errors = self.validate_mutation("registry/materializers.yaml", mutate)
        self.assertTrue(any("materializers.yaml: duplicate id 'pseudepigrapha-tf'" in error for error in errors), errors)

    def test_unknown_materializer_discipline_is_rejected(self):
        def mutate(doc):
            original = next(p for p in doc["plugins"] if p["id"] == "pseudepigrapha-tf")
            original["disciplines"] = ["typo-discipline"]

        errors = self.validate_mutation("registry/materializers.yaml", mutate)
        self.assertTrue(
            any(
                "materializer plugin pseudepigrapha-tf.disciplines" in error
                and "unknown controlled-vocabulary value 'typo-discipline'" in error
                for error in errors
            ),
            errors,
        )

    def test_parent_base_dependency_requires_exact_parent_commit(self):
        def mutate(doc):
            module = next(item for item in doc["resources"] if item["id"] == "cuc-burns")
            dependency = next(
                item
                for item in module["upstream"]["dependencies"]
                if item["role"] == "parent-base"
            )
            dependency["ref"] = "ad69400"

        errors = self.validate_mutation("registry/feature-modules.yaml", mutate)
        self.assertTrue(
            any("parent-base ref must be an immutable 40- or 64-hex commit id" in error for error in errors),
            errors,
        )

    def test_parent_base_dependency_must_name_parent_repository(self):
        def mutate(doc):
            module = next(item for item in doc["resources"] if item["id"] == "cuc-burns")
            dependency = next(
                item
                for item in module["upstream"]["dependencies"]
                if item["role"] == "parent-base"
            )
            dependency["repository"] = "example/wrong-parent"

        errors = self.validate_mutation("registry/feature-modules.yaml", mutate)
        self.assertTrue(
            any("parent-base repository 'example/wrong-parent' must match parent repository" in error for error in errors),
            errors,
        )

    def test_duplicate_resource_id_is_rejected(self):
        def mutate(doc):
            doc["resources"].append(copy.deepcopy(doc["resources"][0]))

        errors = self.validate_mutation("registry/resources.yaml", mutate)
        self.assertTrue(any("duplicate id 'bhsa'" in error for error in errors), errors)

    def test_invalid_provider_reference_is_rejected(self):
        def mutate(doc):
            doc["resources"][0]["provider"] = "missing-provider"

        errors = self.validate_mutation("registry/resources.yaml", mutate)
        self.assertTrue(any("references missing provider 'missing-provider'" in error for error in errors), errors)

    def test_unknown_language_is_rejected(self):
        def mutate(doc):
            doc["resources"][0]["languages"] = ["klingon"]

        errors = self.validate_mutation("registry/resources.yaml", mutate)
        self.assertTrue(any("unknown controlled-vocabulary value 'klingon'" in error for error in errors), errors)

    def test_default_branch_tracking_without_a_dataset_path_is_rejected(self):
        def mutate(doc):
            resource = next(item for item in doc["resources"] if item["id"] == "aleppo")
            del resource["upstream"]["tf_path"]

        errors = self.validate_mutation("registry/resources.yaml", mutate)
        self.assertTrue(any("aleppo" in error and "tf_path" in error for error in errors), errors)

    def test_release_scope_cannot_name_an_unregistered_resource(self):
        errors = self.validate_mutation(
            "registry/v1.3.yaml", lambda doc: doc["required_resources"].append("no-such-corpus")
        )
        self.assertTrue(any("no-such-corpus" in error for error in errors), errors)

    def test_malformed_plugin_id_is_rejected_by_schema(self):
        def mutate(doc):
            doc["plugins"][0]["id"] = "Bad Plugin ID"

        errors = self.validate_mutation("registry/plugins.yaml", mutate)
        self.assertTrue(any("does not match" in error and "Bad Plugin ID" in error for error in errors), errors)

    def test_current_scope_is_not_fixed_to_eight_plugins(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / "registry", root / "registry")
            # Evidence validation reads workflows, tests and runtime locks outside registry/.
            for directory in (".github", "tests", "plugins", "verification"):
                (root / directory).symlink_to(ROOT / directory, target_is_directory=True)
            scope_path = root / "registry/v1.3.yaml"
            scope = yaml.safe_load(scope_path.read_text(encoding="utf-8"))
            # Removing an optional newer plugin must not require validator edits.
            historical = yaml.safe_load((root / "registry/v0.1.yaml").read_text(encoding="utf-8"))
            scope["required_plugins"] = historical["required_plugins"]
            scope_path.write_text(yaml.safe_dump(scope), encoding="utf-8")
            self.assertEqual(validate_registry(root), [])

    def test_every_v01_resource_has_integration_coverage_metadata(self):
        with (ROOT / "registry/v0.1.yaml").open("r", encoding="utf-8") as fh:
            scope = yaml.safe_load(fh)
        with (ROOT / "registry/resources.yaml").open("r", encoding="utf-8") as fh:
            resources = {item["id"]: item for item in yaml.safe_load(fh)["resources"]}

        for resource_id in scope["required_resources"]:
            resource = resources[resource_id]
            self.assertTrue(resource["upstream"]["repository"], resource_id)
            self.assertTrue(resource["acquisition"]["strategy"], resource_id)
            self.assertIn(resource["verification"]["status"], {"community", "verified", "experimental"})
            self.assertTrue(resource["source_snapshot"]["source"], resource_id)
            self.assertTrue(resource["source_snapshot"]["checked_at"], resource_id)

    def test_v01_collections_use_complete_indexed_discovery(self):
        with (ROOT / "registry/resources.yaml").open("r", encoding="utf-8") as fh:
            resources = {item["id"]: item for item in yaml.safe_load(fh)["resources"]}
        for resource_id in ("bible", "patristics", "greek_literature", "translatin-manif"):
            resource = resources[resource_id]
            self.assertEqual(resource["kind"], "collection")
            self.assertEqual(resource["acquisition"]["strategy"], "collection")
            self.assertEqual(resource["collection"]["discovery"], "indexed")
            self.assertTrue(resource["collection"]["lazy_members"])
            index_path = ROOT / resource["collection"]["member_index"]
            index = yaml.safe_load(index_path.read_text(encoding="utf-8"))
            self.assertEqual(index["index_status"], "complete")
            self.assertRegex(index["source_revision"], r"^[0-9a-f]{40}$")
            self.assertGreater(len(index["members"]), 0)

    def test_indexed_collection_rejects_dynamic_or_partial_index(self):
        def mutate(doc):
            doc["index_status"] = "dynamic"
            doc["members"] = []

        errors = self.validate_mutation("registry/collections/bible.yaml", mutate)
        self.assertTrue(
            any("indexed discovery requires collection index_status='complete'" in error for error in errors),
            errors,
        )

    def test_tlhdig_uses_community_integration_status(self):
        with (ROOT / "registry/resources.yaml").open("r", encoding="utf-8") as fh:
            resources = {item["id"]: item for item in yaml.safe_load(fh)["resources"]}
        self.assertEqual(resources["TLHdig-TF"]["verification"]["status"], "community")


if __name__ == "__main__":
    unittest.main()
