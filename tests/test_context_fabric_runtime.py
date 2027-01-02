from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_SRC = ROOT / "plugins" / "context-fabric" / "src"
if str(PLUGIN_SRC) not in sys.path:
    sys.path.insert(0, str(PLUGIN_SRC))

from agora_context_fabric.catalog import Catalog, ResourceSpec
from agora_context_fabric.gitstore import GitStore
from agora_context_fabric.resolver import (
    CollectionMember,
    ContextFabricResolver,
    PreparedCorpus,
    PreparedFeatureModule,
    member_id_from_path,
    select_dataset_root,
)
from agora_context_fabric.service import ContextFabricService


class CatalogTests(unittest.TestCase):
    def test_catalog_contains_v01_scope_and_registered_feature_modules(self):
        catalog = Catalog.from_registry(ROOT)
        with (ROOT / "registry/v0.1.yaml").open("r", encoding="utf-8") as fh:
            import yaml

            scope = yaml.safe_load(fh)
        self.assertTrue(set(scope["required_resources"]).issubset(catalog.ids()))
        self.assertEqual(catalog.get("bhsa-cantillation-trees").parent, "bhsa")
        self.assertEqual(catalog.get("bhsa-cantillation-trees").parent_versions, ("2021",))

    def test_catalog_preserves_collection_semantics(self):
        catalog = Catalog.from_registry(ROOT)
        for resource_id in ("bible", "patristics", "greek_literature", "translatin-manif"):
            resource = catalog.get(resource_id)
            self.assertEqual(resource.kind, "collection")
            self.assertIsNotNone(resource.member_index)
            self.assertEqual(resource.collection_discovery, "indexed")
            self.assertEqual(resource.member_id_scheme, "stable-relative-id")
            self.assertTrue(resource.lazy_members)


class SelectionTests(unittest.TestCase):
    def test_select_dataset_root_prefers_highest_version_under_tf(self):
        roots = ["tf/0.1", "tf/0.9", "tf/0.10", "docs/tf/99"]
        self.assertEqual(select_dataset_root(roots), "tf/0.10")

    def test_select_dataset_root_rejects_empty_candidate_set(self):
        with self.assertRaises(ValueError):
            select_dataset_root([])

    def test_member_id_is_stable_and_path_sensitive(self):
        a = member_id_from_path("Homer/Iliad/tf/1.0")
        b = member_id_from_path("Homer/Iliad/tf/2.0")
        c = member_id_from_path("Homer/Odyssey/tf/1.0")
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)


class GitStoreTests(unittest.TestCase):
    @staticmethod
    def _init_repo(source: Path) -> None:
        import subprocess

        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=source, check=True)
        subprocess.run(["git", "config", "user.email", "tests@example.invalid"], cwd=source, check=True)
        subprocess.run(["git", "config", "user.name", "Agora Tests"], cwd=source, check=True)

    @staticmethod
    def _commit(source: Path, message: str = "fixture") -> None:
        import subprocess

        subprocess.run(["git", "add", "."], cwd=source, check=True)
        subprocess.run(["git", "commit", "-qm", message], cwd=source, check=True)

    def _make_repository(self, root: Path) -> Path:
        source = root / "source"
        source.mkdir()
        self._init_repo(source)
        for version in ("1.0", "2.0"):
            tf = source / "tf" / version
            tf.mkdir(parents=True)
            (tf / "otype.tf").write_text("@node\n", encoding="utf-8")
            (tf / "word.tf").write_text(f"version-{version}\n", encoding="utf-8")
        large = source / "unrelated-large-file.bin"
        large.write_bytes(b"x" * 1024)
        self._commit(source)
        return source

    def _make_module_repository(self, root: Path, feature_text: str = "module\n") -> Path:
        source = root / "module-source"
        source.mkdir()
        self._init_repo(source)
        tf = source / "tf" / "2.0"
        tf.mkdir(parents=True)
        (tf / "addon.tf").write_text(feature_text, encoding="utf-8")
        self._commit(source)
        return source

    def test_metadata_clone_discovers_dataset_roots_without_full_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            source = self._make_repository(tmp_path)
            store = GitStore(tmp_path / "cache")
            repo = store.ensure_metadata(str(source), cache_key="fixture")
            self.assertEqual(store.dataset_roots(repo), ["tf/1.0", "tf/2.0"])
            self.assertFalse((repo / "unrelated-large-file.bin").exists())
            self.assertFalse((repo / "tf/1.0/otype.tf").exists())

    def test_materialize_fetches_only_selected_dataset_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            source = self._make_repository(tmp_path)
            store = GitStore(tmp_path / "cache")
            repo = store.ensure_metadata(str(source), cache_key="fixture")
            selected = store.materialize(repo, "tf/2.0")
            self.assertTrue((selected / "otype.tf").is_file())
            self.assertFalse((repo / "tf/1.0/otype.tf").exists())
            self.assertFalse((repo / "unrelated-large-file.bin").exists())

    def test_materialize_feature_module_does_not_require_otype(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            source = self._make_module_repository(tmp_path)
            store = GitStore(tmp_path / "cache")
            repo = store.ensure_metadata(str(source), cache_key="module")
            selected = store.materialize_feature_module(repo, "tf/2.0")
            self.assertTrue((selected / "addon.tf").is_file())
            self.assertFalse((selected / "otype.tf").exists())


class ResolverTests(unittest.TestCase):
    def _make_collection_repository(self, root: Path) -> Path:
        source = root / "collection-source"
        source.mkdir()
        GitStoreTests._init_repo(source)
        datasets = [
            "Homer/Iliad/tf/1.0",
            "Homer/Iliad/tf/2.0",
            "Homer/Odyssey/tf/1.0",
        ]
        for dataset in datasets:
            tf = source / dataset
            tf.mkdir(parents=True)
            title = Path(dataset).parts[1]
            (tf / "otype.tf").write_text("@node\n", encoding="utf-8")
            (tf / "text.tf").write_text(dataset, encoding="utf-8")
            (tf / "_book.tf").write_text(
                "@node\n"
                "@author=Homer\n"
                f"@_book={title}\n"
                f"@urn=urn:cts:greekLit:fixture.{title.casefold()}\n"
                "\n1\t" + title + "\n",
                encoding="utf-8",
            )
        (source / "huge-source.xml").write_bytes(b"z" * 2048)
        GitStoreTests._commit(source)
        return source

    def test_prepare_ordinary_resource_selects_latest_tf_dataset(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            source = GitStoreTests()._make_repository(tmp_path)
            catalog = Catalog(
                [
                    ResourceSpec(
                        id="fixture",
                        name="Fixture corpus",
                        plugin="context-fabric",
                        provider="context-fabric",
                        kind="corpus",
                        repository=str(source),
                        languages=("test",),
                        disciplines=("testing",),
                    )
                ]
            )
            resolver = ContextFabricResolver(catalog, GitStore(tmp_path / "cache"))
            prepared = resolver.prepare("fixture")
            self.assertEqual(prepared.relative_path, "tf/2.0")
            self.assertEqual(prepared.logical_name, "fixture")
            self.assertTrue((prepared.path / "otype.tf").is_file())

    def test_selected_feature_module_is_composed_with_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            parent_source = GitStoreTests()._make_repository(tmp_path)
            module_source = GitStoreTests()._make_module_repository(tmp_path)
            catalog = Catalog(
                [
                    ResourceSpec(
                        id="fixture",
                        name="Fixture corpus",
                        plugin="context-fabric",
                        provider="context-fabric",
                        kind="corpus",
                        repository=str(parent_source),
                        languages=("test",),
                        disciplines=("testing",),
                    ),
                    ResourceSpec(
                        id="fixture-addon",
                        name="Fixture add-on",
                        plugin="context-fabric",
                        provider="context-fabric",
                        kind="feature-module",
                        repository=str(module_source),
                        languages=("test",),
                        disciplines=("testing",),
                        tf_path="tf/2.0",
                        parent="fixture",
                        parent_versions=("2.0",),
                        module_path="example/fixture-addon/tf",
                        module_status="optional",
                    ),
                ]
            )
            resolver = ContextFabricResolver(catalog, GitStore(tmp_path / "cache"))
            prepared = resolver.prepare_with_modules("fixture", modules=["fixture-addon"])
            self.assertTrue((prepared.path / "otype.tf").is_file())
            self.assertTrue((prepared.path / "word.tf").is_file())
            self.assertTrue((prepared.path / "addon.tf").is_file())
            self.assertEqual(prepared.logical_name, "fixture+fixture-addon")
            self.assertEqual([module.resource_id for module in prepared.modules], ["fixture-addon"])

    def test_feature_module_parent_version_is_enforced_before_materialization(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            parent_source = GitStoreTests()._make_repository(tmp_path)
            module_source = GitStoreTests()._make_module_repository(tmp_path)
            catalog = Catalog(
                [
                    ResourceSpec(
                        id="fixture",
                        name="Fixture corpus",
                        plugin="context-fabric",
                        provider="context-fabric",
                        kind="corpus",
                        repository=str(parent_source),
                        languages=("test",),
                        disciplines=("testing",),
                    ),
                    ResourceSpec(
                        id="legacy-addon",
                        name="Legacy add-on",
                        plugin="context-fabric",
                        provider="context-fabric",
                        kind="feature-module",
                        repository=str(module_source),
                        languages=("test",),
                        disciplines=("testing",),
                        tf_path="tf/2.0",
                        parent="fixture",
                        parent_versions=("1.0",),
                        module_path="example/legacy-addon/tf",
                        module_status="legacy",
                    ),
                ]
            )
            resolver = ContextFabricResolver(catalog, GitStore(tmp_path / "cache"))
            with self.assertRaisesRegex(ValueError, "not compatible"):
                resolver.prepare_with_modules("fixture", modules=["legacy-addon"])

    def _local_module_catalog(self, parent_source: Path, **overrides) -> Catalog:
        spec = dict(
            id="fixture-local",
            name="Fixture local module",
            plugin="context-fabric",
            provider="context-fabric",
            kind="feature-module",
            repository="example/fixture-local",
            languages=("test",),
            disciplines=("testing",),
            tf_path="tf/2.0",
            acquisition_strategy="local-module",
            parent="fixture",
            parent_versions=("2.0",),
            module_path="example/fixture-local/tf",
            module_status="community",
        )
        spec.update(overrides)
        return Catalog(
            [
                ResourceSpec(
                    id="fixture",
                    name="Fixture corpus",
                    plugin="context-fabric",
                    provider="context-fabric",
                    kind="corpus",
                    repository=str(parent_source),
                    languages=("test",),
                    disciplines=("testing",),
                ),
                ResourceSpec(**spec),
            ]
        )

    def test_local_feature_module_is_composed_from_the_local_modules_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            parent_source = GitStoreTests()._make_repository(tmp_path)
            store = GitStore(tmp_path / "cache")
            resolver = ContextFabricResolver(self._local_module_catalog(parent_source), store)

            with self.assertRaisesRegex(FileNotFoundError, "not materialized.*example/fixture-local"):
                resolver.prepare_with_modules("fixture", modules=["fixture-local"])

            local = store.local_feature_module_path("fixture-local", "tf/2.0")
            local.mkdir(parents=True)
            (local / "addon.tf").write_text("local\n", encoding="utf-8")
            prepared = resolver.prepare_with_modules("fixture", modules=["fixture-local"])
            self.assertEqual(prepared.logical_name, "fixture+fixture-local")
            self.assertTrue((prepared.path / "otype.tf").is_file())
            self.assertEqual((prepared.path / "addon.tf").read_text(encoding="utf-8"), "local\n")
            self.assertTrue(prepared.modules[0].source_revision.startswith("local-"))

            # The overlay links an immutable content snapshot, never the mutable
            # local-modules directory.
            self.assertTrue(prepared.modules[0].path.is_relative_to(store.snapshots_dir))
            self.assertEqual(
                prepared.modules[0].path.parts[-3:],
                ("feature-modules", "tf", "2.0"),
            )

            # Rewriting the module in place (same size, timestamp preserved) must
            # neither change the already composed overlay nor reuse it.
            stat = (local / "addon.tf").stat()
            (local / "addon.tf").write_text("bravo\n", encoding="utf-8")
            os.utime(local / "addon.tf", ns=(stat.st_atime_ns, stat.st_mtime_ns))
            self.assertEqual((prepared.path / "addon.tf").read_text(encoding="utf-8"), "local\n")
            refreshed = resolver.prepare_with_modules("fixture", modules=["fixture-local"])
            self.assertNotEqual(refreshed.path, prepared.path)
            self.assertNotEqual(
                refreshed.modules[0].source_revision, prepared.modules[0].source_revision
            )
            self.assertEqual((refreshed.path / "addon.tf").read_text(encoding="utf-8"), "bravo\n")
            self.assertEqual((prepared.path / "addon.tf").read_text(encoding="utf-8"), "local\n")

            # Identical content resolves to the same snapshot and overlay again.
            again = resolver.prepare_with_modules("fixture", modules=["fixture-local"])
            self.assertEqual(again.path, refreshed.path)

    def test_local_feature_module_rejects_parent_warp_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            parent_source = GitStoreTests()._make_repository(tmp_path)
            store = GitStore(tmp_path / "cache")
            local = store.local_feature_module_path("fixture-local", "tf/2.0")
            local.mkdir(parents=True)
            (local / "otype.tf").write_text("@node\n", encoding="utf-8")
            resolver = ContextFabricResolver(self._local_module_catalog(parent_source), store)
            with self.assertRaisesRegex(ValueError, "parent warp file"):
                resolver.prepare_with_modules("fixture", modules=["fixture-local"])

    def test_feature_module_parent_base_revision_is_enforced(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            parent_source = GitStoreTests()._make_repository(tmp_path)
            store = GitStore(tmp_path / "cache")
            local = store.local_feature_module_path("fixture-local", "tf/2.0")
            local.mkdir(parents=True)
            (local / "addon.tf").write_text("local\n", encoding="utf-8")
            dependencies = (
                {"repository": "example/fixture", "ref": "0" * 40, "role": "parent-base"},
            )
            resolver = ContextFabricResolver(
                self._local_module_catalog(parent_source, dependencies=dependencies), store
            )
            with self.assertRaisesRegex(RuntimeError, "required revision"):
                resolver.prepare_with_modules("fixture", modules=["fixture-local"])

            actual = resolver.prepare("fixture").source_revision
            dependencies = (
                {"repository": "example/fixture", "ref": actual, "role": "parent-base"},
            )
            resolver = ContextFabricResolver(
                self._local_module_catalog(parent_source, dependencies=dependencies), store
            )
            prepared = resolver.prepare_with_modules("fixture", modules=["fixture-local"])
            self.assertTrue((prepared.path / "addon.tf").is_file())

    def test_corpus_source_revision_selects_cached_parent_after_head_moves(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            parent_source = GitStoreTests()._make_repository(tmp_path)
            store = GitStore(tmp_path / "cache")
            local = store.local_feature_module_path("fixture-local", "tf/2.0")
            local.mkdir(parents=True)
            (local / "addon.tf").write_text("local\n", encoding="utf-8")

            resolver = ContextFabricResolver(self._local_module_catalog(parent_source), store)
            reviewed = resolver.prepare("fixture").source_revision
            dependencies = (
                {"repository": "example/fixture", "ref": reviewed, "role": "parent-base"},
            )
            resolver = ContextFabricResolver(
                self._local_module_catalog(parent_source, dependencies=dependencies), store
            )

            # Upstream moves on; HEAD no longer matches the module's parent-base.
            (parent_source / "tf" / "2.0" / "word.tf").write_text("moved\n", encoding="utf-8")
            GitStoreTests._commit(parent_source, "move on")
            # The module constraint selects its own parent revision, not the
            # default corpus selection. Populate the current default first.
            latest = resolver.prepare("fixture").source_revision
            self.assertNotEqual(reviewed, latest)
            scoped = resolver.prepare_with_modules("fixture", modules=["fixture-local"])
            self.assertEqual(scoped.source_revision, reviewed)
            self.assertEqual((scoped.path / "word.tf").read_text(encoding="utf-8"), "version-2.0\n")
            with store.source_policy("offline"):
                self.assertEqual(resolver.prepare("fixture").source_revision, latest)
                self.assertEqual(
                    resolver.prepare_with_modules("fixture", modules=["fixture-local"]).source_revision,
                    reviewed,
                )
            with self.assertRaisesRegex(ValueError, "revision"):
                resolver.prepare_with_modules("fixture", source_revision=latest, modules=["fixture-local"])

            with self.assertRaisesRegex(ValueError, "immutable commit id"):
                resolver.prepare_with_modules(
                    "fixture", source_revision="HEAD~1", modules=["fixture-local"]
                )

            prepared = resolver.prepare_with_modules(
                "fixture", source_revision=reviewed, modules=["fixture-local"]
            )
            self.assertEqual(prepared.source_revision, reviewed)
            self.assertEqual(
                (prepared.path / "word.tf").read_text(encoding="utf-8"), "version-2.0\n"
            )
            self.assertTrue((prepared.path / "addon.tf").is_file())

    def test_module_required_parent_can_be_acquired_on_cold_cache(self):
        import subprocess

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = GitStoreTests()._make_repository(root)
            reviewed = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=source, text=True
            ).strip()
            (source / "tf" / "2.0" / "word.tf").write_text("new default\n", encoding="utf-8")
            GitStoreTests._commit(source, "move default")
            latest = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=source, text=True
            ).strip()
            store = GitStore(root / "cache")
            local = store.local_feature_module_path("fixture-local", "tf/2.0")
            local.mkdir(parents=True)
            (local / "addon.tf").write_text("local\n", encoding="utf-8")
            catalog = self._local_module_catalog(source, dependencies=(
                {"repository": str(source), "ref": reviewed, "role": "parent-base"},
            ))
            resolver = ContextFabricResolver(catalog, store)
            with store.source_policy("require-fresh"):
                prepared = resolver.prepare_with_modules("fixture", modules=["fixture-local"])
            self.assertEqual(prepared.source_revision, reviewed)
            self.assertEqual((prepared.path / "word.tf").read_text(encoding="utf-8"), "version-2.0\n")
            with store.source_policy("offline"):
                with self.assertRaisesRegex(RuntimeError, "no cached selected revision"):
                    resolver.prepare("fixture")
                self.assertEqual(resolver.prepare_with_modules("fixture", modules=["fixture-local"]).source_revision, reviewed)
            self.assertEqual(resolver.prepare("fixture").source_revision, latest)
            with store.source_policy("offline"):
                self.assertEqual(resolver.prepare("fixture").source_revision, latest)
                self.assertEqual(
                    resolver.prepare_with_modules("fixture", modules=["fixture-local"]).source_revision,
                    reviewed,
                )

    def test_offline_module_reuse_retains_required_ref_after_default_refresh(self):
        import subprocess

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = GitStoreTests()._make_repository(root)
            reviewed = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=source, text=True
            ).strip()
            store = GitStore(root / "cache")
            local = store.local_feature_module_path("fixture-local", "tf/2.0")
            local.mkdir(parents=True)
            (local / "addon.tf").write_text("local\n", encoding="utf-8")
            catalog = self._local_module_catalog(source, dependencies=(
                {"repository": str(source), "ref": reviewed, "role": "parent-base"},
            ))
            resolver = ContextFabricResolver(catalog, store)
            self.assertEqual(resolver.prepare("fixture").source_revision, reviewed)
            # No previous online opt-in has created a scoped ref.
            with store.source_policy("offline"):
                self.assertEqual(resolver.prepare_with_modules(
                    "fixture", modules=["fixture-local"]
                ).source_revision, reviewed)
            (source / "tf" / "2.0" / "word.tf").write_text("new default\n", encoding="utf-8")
            GitStoreTests._commit(source, "move default")
            latest = resolver.prepare("fixture").source_revision
            self.assertNotEqual(reviewed, latest)
            with store.source_policy("offline"):
                self.assertEqual(resolver.prepare("fixture").source_revision, latest)
                reopened = resolver.prepare_with_modules("fixture", modules=["fixture-local"])
                self.assertEqual(reopened.source_revision, reviewed)
                self.assertEqual((reopened.path / "word.tf").read_text(encoding="utf-8"), "version-2.0\n")
                self.assertEqual(resolver.prepare("fixture").source_revision, latest)

    def test_conflicting_module_parent_revisions_fail_before_acquisition(self):
        from dataclasses import replace
        from unittest.mock import Mock

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            catalog = self._local_module_catalog(root, dependencies=(
                {"repository": str(root), "ref": "a" * 40, "role": "parent-base"},
            ))
            parent = catalog.get("fixture")
            first = catalog.get("fixture-local")
            other = replace(first, id="other", dependencies=(
                {"repository": str(root), "ref": "b" * 40, "role": "parent-base"},
            ))
            store = Mock()
            resolver = ContextFabricResolver(Catalog((parent, first, other)), store)
            # Preflight itself is pure: conflicting pins cannot cause acquisition.
            with self.assertRaisesRegex(ValueError, "incompatible parent revisions"):
                resolver._module_parent_requirements(
                    parent.id, (first.id, other.id), "2.0", None,
                )
            store.assert_not_called()
            self.assertEqual(store.method_calls, [])
            same = replace(other, dependencies=first.dependencies)
            resolver = ContextFabricResolver(Catalog((parent, first, same)), store)
            self.assertEqual(
                resolver._module_parent_requirements(parent.id, (first.id, same.id), None, None),
                ("a" * 40, "2.0"),
            )

    def test_scoped_module_can_use_historical_version_despite_new_default_path(self):
        from dataclasses import replace
        import subprocess

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = GitStoreTests()._make_repository(root)
            reviewed = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=source, text=True
            ).strip()
            tf = source / "tf" / "3.0"
            tf.mkdir()
            (tf / "otype.tf").write_text("@node\n", encoding="utf-8")
            (tf / "word.tf").write_text("new version\n", encoding="utf-8")
            GitStoreTests._commit(source, "promote corpus")
            latest = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=source, text=True
            ).strip()
            base_catalog = self._local_module_catalog(source, dependencies=(
                {"repository": str(source), "ref": reviewed, "role": "parent-base"},
            ))
            catalog = Catalog((
                replace(base_catalog.get("fixture"), ref=latest, tf_path="tf/3.0"),
                base_catalog.get("fixture-local"),
            ))
            store = GitStore(root / "cache")
            local = store.local_feature_module_path("fixture-local", "tf/2.0")
            local.mkdir(parents=True)
            (local / "addon.tf").write_text("local\n", encoding="utf-8")
            resolver = ContextFabricResolver(catalog, store)
            self.assertEqual(resolver.prepare("fixture").version, "3.0")
            with store.source_policy("require-fresh") as policy:
                scoped = resolver.prepare_with_modules("fixture", modules=["fixture-local"])
                self.assertEqual(policy.selections["fixture"].revision, reviewed)
                self.assertTrue(policy.selections["fixture"].source_revision_verified)
            self.assertEqual((scoped.version, scoped.source_revision), ("2.0", reviewed))
            with store.source_policy("offline"):
                self.assertEqual(resolver.prepare("fixture").source_revision, latest)
                self.assertEqual(resolver.prepare_with_modules(
                    "fixture", modules=["fixture-local"]
                ).source_revision, reviewed)
            with self.assertRaisesRegex(ValueError, "not compatible"):
                resolver.prepare_with_modules("fixture", version="3.0", modules=["fixture-local"])

    def test_registry_pinned_module_never_accepts_stale_cached_module_source(self):
        from dataclasses import replace
        import subprocess

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            parent_source = GitStoreTests()._make_repository(root)
            module_source = GitStoreTests()._make_module_repository(root)
            parent_revision = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=parent_source, text=True
            ).strip()
            old_module_revision = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=module_source, text=True
            ).strip()
            store = GitStore(root / "cache")
            base = self._local_module_catalog(parent_source, dependencies=(
                {"repository": str(parent_source), "ref": parent_revision, "role": "parent-base"},
            ))
            parent = base.get("fixture")
            module = replace(base.get("fixture-local"), repository=str(module_source),
                             acquisition_strategy="repository", ref=old_module_revision)
            resolver = ContextFabricResolver(Catalog((parent, module)), store)
            initial = resolver.prepare_with_modules(parent.id, modules=[module.id])
            self.assertEqual(initial.modules[0].source_revision, old_module_revision)
            (module_source / "tf/2.0/addon.tf").write_text("new module\n", encoding="utf-8")
            GitStoreTests._commit(module_source, "promote module")
            new_module_revision = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=module_source, text=True
            ).strip()
            new_module = replace(module, ref=new_module_revision)
            resolver = ContextFabricResolver(Catalog((parent, new_module)), store)
            with store.source_policy("offline"):
                with self.assertRaisesRegex((ValueError, RuntimeError), "revision"):
                    resolver.prepare_with_modules(parent.id, modules=[module.id])
            updated = resolver.prepare_with_modules(parent.id, modules=[module.id])
            self.assertEqual(updated.modules[0].source_revision, new_module_revision)
            self.assertEqual((updated.path / "addon.tf").read_text(encoding="utf-8"), "new module\n")
            with store.source_policy("offline"):
                self.assertEqual(resolver.prepare_with_modules(
                    parent.id, modules=[module.id]
                ).modules[0].source_revision, new_module_revision)

    def test_required_parent_connectivity_fallback_never_uses_default_revision(self):
        import subprocess
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = GitStoreTests()._make_repository(root)
            reviewed = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=source, text=True
            ).strip()
            (source / "tf/2.0/word.tf").write_text("new default\n", encoding="utf-8")
            GitStoreTests._commit(source, "move default")
            store = GitStore(root / "cache")
            catalog = self._local_module_catalog(source, dependencies=(
                {"repository": str(source), "ref": reviewed, "role": "parent-base"},
            ))
            module = store.local_feature_module_path("fixture-local", "tf/2.0")
            module.mkdir(parents=True)
            (module / "addon.tf").write_text("local\n", encoding="utf-8")
            resolver = ContextFabricResolver(catalog, store)
            default = resolver.prepare("fixture").source_revision
            self.assertNotEqual(reviewed, default)
            network_error = subprocess.CalledProcessError(
                128, ["git", "fetch"], stderr="Could not resolve host: example.invalid",
            )
            with patch.object(store, "_select_scoped", side_effect=network_error):
                with store.source_policy("prefer-fresh"):
                    with self.assertRaisesRegex(RuntimeError, "no cached selected"):
                        resolver.prepare_with_modules("fixture", modules=["fixture-local"])
            prepared = resolver.prepare_with_modules("fixture", modules=["fixture-local"])
            self.assertEqual(prepared.source_revision, reviewed)
            with patch.object(store, "_select_scoped", side_effect=network_error):
                with store.source_policy("prefer-fresh") as policy:
                    cached = resolver.prepare_with_modules("fixture", modules=["fixture-local"])
                    self.assertEqual(cached.source_revision, reviewed)
                    self.assertFalse(policy.allow_network)
                    self.assertEqual(policy.selections["fixture"].source_resolution, "cached")
                    self.assertFalse(policy.selections["fixture"].source_revision_verified)
                with store.source_policy("require-fresh"):
                    with self.assertRaisesRegex(RuntimeError, "fresh upstream resolution failed"):
                        resolver.prepare_with_modules("fixture", modules=["fixture-local"])
            with store.source_policy("offline"):
                self.assertEqual(resolver.prepare("fixture").source_revision, default)

    def test_collection_members_are_discovered_and_loaded_individually(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            source = self._make_collection_repository(tmp_path)
            catalog = Catalog(
                [
                    ResourceSpec(
                        id="greek",
                        name="Greek fixture",
                        plugin="context-fabric",
                        provider="context-fabric",
                        kind="collection",
                        repository=str(source),
                        languages=("greek",),
                        disciplines=("classics",),
                    )
                ]
            )
            resolver = ContextFabricResolver(catalog, GitStore(tmp_path / "cache"))
            members = resolver.list_members("greek")
            self.assertEqual(len(members), 2)
            iliad = next(member for member in members if member.title == "Iliad")
            self.assertEqual(iliad.relative_path, "Homer/Iliad/tf/2.0")
            prepared = resolver.prepare("greek", member_id=iliad.id)
            self.assertEqual(prepared.relative_path, "Homer/Iliad/tf/2.0")
            self.assertTrue((prepared.path / "otype.tf").is_file())
            self.assertFalse((prepared.path.parents[3] / "huge-source.xml").exists())

    def test_collection_requires_member_id_for_prepare(self):
        resource = ResourceSpec(
            id="greek",
            name="Greek fixture",
            plugin="context-fabric",
            provider="context-fabric",
            kind="collection",
            repository="unused/repository",
            languages=("greek",),
            disciplines=("classics",),
        )
        catalog = Catalog([resource])

        class NoCloneStore:
            def ensure_metadata(self, *_args, **_kwargs):
                raise AssertionError("collection validation must happen before cloning")

        resolver = ContextFabricResolver(catalog, NoCloneStore())
        with self.assertRaisesRegex(ValueError, "member_id is required"):
            resolver.prepare("greek")


class FakeResolver:
    def list_members(self, resource_id: str):
        return [
            CollectionMember(
                id="iliad-a1b2c3d4",
                resource_id=resource_id,
                relative_path="Homer/Iliad/tf/1.0",
                identity_path="Homer/Iliad",
                author="Homer",
                title="Iliad",
            ),
            CollectionMember(
                id="odyssey-e5f6a7b8",
                resource_id=resource_id,
                relative_path="Homer/Odyssey/tf/1.0",
                identity_path="Homer/Odyssey",
                author="Homer",
                title="Odyssey",
            ),
        ]

    def search_members(self, resource_id: str, query: str):
        return [
            member
            for member in self.list_members(resource_id)
            if query.casefold() in f"{member.author} {member.title}".casefold()
        ]

    def prepare(self, resource_id: str, *, member_id: str | None = None):
        return PreparedCorpus(
            resource_id=resource_id,
            member_id=member_id,
            logical_name=resource_id if member_id is None else f"{resource_id}:{member_id}",
            relative_path="tf/1.0",
            path=Path("/tmp/agora-fixture/tf/1.0"),
        )

    def prepare_with_modules(self, resource_id: str, *, member_id=None, modules=None):
        prepared = self.prepare(resource_id, member_id=member_id)
        if not modules:
            return prepared
        selected = tuple(
            PreparedFeatureModule(
                resource_id=module_id,
                parent_resource_id=resource_id,
                module_path=f"example/{module_id}/tf",
                relative_path="tf/1.0",
                path=Path(f"/tmp/{module_id}"),
            )
            for module_id in modules
        )
        return PreparedCorpus(
            resource_id=prepared.resource_id,
            member_id=prepared.member_id,
            logical_name=prepared.logical_name,
            relative_path=prepared.relative_path,
            path=Path("/tmp/agora-fixture/overlay"),
            modules=selected,
        )


class FakeLoader:
    def __init__(self):
        self.calls: list[tuple[str, str | None, object]] = []

    def load(self, path: str, name: str | None = None, features=None):
        self.calls.append((path, name, features))
        return {"name": name, "path": path, "features": features}


class ServiceTests(unittest.TestCase):
    def test_resource_discovery_filters_the_canonical_catalog(self):
        service = ContextFabricService(
            Catalog.from_registry(ROOT),
            FakeResolver(),
            FakeLoader(),
        )

        hittite = service.list_resources(language="hittite")
        self.assertIn("TLHdig-TF", [item["id"] for item in hittite])
        self.assertTrue(all("hittite" in item["languages"] for item in hittite))

        collections = service.list_resources(kind="collection")
        self.assertIn("patristics", {item["id"] for item in collections})
        self.assertEqual({item["kind"] for item in collections}, {"collection"})

        modules = service.list_resources(kind="feature-module")
        self.assertIn("bhsa-cantillation-trees", {item["id"] for item in modules})
        self.assertEqual({item["kind"] for item in modules}, {"feature-module"})

        dead = service.list_resources(query="dead sea", kind="corpus")
        self.assertIn("dss", [item["id"] for item in dead])
        self.assertNotIn("bhsa", [item["id"] for item in dead])

    def test_parent_description_surfaces_registered_modules_without_resolution(self):
        service = ContextFabricService(Catalog.from_registry(ROOT), FakeResolver(), FakeLoader())
        bhsa = service.describe_resource("bhsa")
        self.assertIsNone(bhsa["default_version"])
        self.assertIsNone(bhsa["available_modules"])
        ids = {module["id"] for module in bhsa["registered_modules"]}
        self.assertIn("bhsa-cantillation-trees", ids)
        module = service.describe_resource("bhsa-cantillation-trees")
        self.assertEqual(module["parent"], "bhsa")
        self.assertEqual(module["compatibility"]["parent_versions"], ["2021"])
        self.assertEqual(
            module["source"]["dependencies"],
            [
                {
                    "repository": "openscriptures/morphhb",
                    "ref": "3d15126fb1ef74867fc1434be1942e837932691f",
                    "role": "source-data",
                },
                {
                    "repository": "ETCBC/bhsa",
                    "ref": "4db00e2157915495e1a4d3d57e41223df24775da",
                    "role": "parent-base",
                },
            ],
        )

    def test_collection_member_search_is_paginated(self):
        greek = ResourceSpec(
            id="greek",
            name="Greek fixture",
            plugin="context-fabric",
            provider="context-fabric",
            kind="collection",
            repository="unused/repository",
            languages=("greek",),
            disciplines=("classics",),
        )
        service = ContextFabricService(
            Catalog([greek]),
            FakeResolver(),
            FakeLoader(),
        )
        page = service.list_collection_members("greek", query="homer", offset=1, limit=1)
        self.assertEqual(page["total"], 2)
        self.assertEqual(page["offset"], 1)
        self.assertEqual(page["limit"], 1)
        self.assertEqual([item["title"] for item in page["items"]], ["Odyssey"])

    def test_pagination_arguments_are_validated_before_resolution(self):
        greek = ResourceSpec(
            id="greek",
            name="Greek fixture",
            plugin="context-fabric",
            provider="context-fabric",
            kind="collection",
            repository="unused/repository",
            languages=("greek",),
            disciplines=("classics",),
        )
        service = ContextFabricService(
            Catalog([greek]),
            FakeResolver(),
            FakeLoader(),
        )
        with self.assertRaises(ValueError):
            service.list_collection_members("greek", offset=-1, limit=5)
        with self.assertRaises(ValueError):
            service.list_collection_members("greek", offset=0, limit=0)
        with self.assertRaises(ValueError):
            service.list_collection_members("greek", offset=0, limit=101)

    def test_loading_prepares_then_delegates_to_corpus_manager(self):
        corpus = ResourceSpec(
            id="fixture",
            name="Fixture",
            plugin="context-fabric",
            provider="context-fabric",
            kind="corpus",
            repository="unused/repository",
            languages=("test",),
            disciplines=("testing",),
        )
        loader = FakeLoader()
        service = ContextFabricService(Catalog([corpus]), FakeResolver(), loader)
        result = service.load_resource("fixture", features=["lex", "sp"])
        self.assertEqual(result["resource_id"], "fixture")
        self.assertEqual(result["logical_name"], "fixture")
        self.assertEqual(result["features"], ["lex", "sp"])
        self.assertEqual(
            loader.calls,
            [("/tmp/agora-fixture/tf/1.0", "fixture", ["lex", "sp"])],
        )

    def test_loading_passes_selected_modules_through_resolver_overlay(self):
        corpus = ResourceSpec(
            id="fixture",
            name="Fixture",
            plugin="context-fabric",
            provider="context-fabric",
            kind="corpus",
            repository="unused/repository",
            languages=("test",),
            disciplines=("testing",),
        )
        module = ResourceSpec(
            id="addon",
            name="Add-on",
            plugin="context-fabric",
            provider="context-fabric",
            kind="feature-module",
            repository="unused/module",
            languages=("test",),
            disciplines=("testing",),
            parent="fixture",
            parent_versions=("1.0",),
            module_path="example/addon/tf",
            module_status="optional",
        )
        loader = FakeLoader()
        service = ContextFabricService(Catalog([corpus, module]), FakeResolver(), loader)
        result = service.load("fixture", modules=["addon"])
        self.assertEqual([item["id"] for item in result["modules"]], ["addon"])
        self.assertEqual(loader.calls[0][0], "/tmp/agora-fixture/overlay")


if __name__ == "__main__":
    unittest.main()
