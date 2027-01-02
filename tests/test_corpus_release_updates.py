"""Pinned corpora get newer upstream data proposed, one pull request each."""

from __future__ import annotations

import hashlib
import io
import re
import shutil
import tempfile
import unittest
import zipfile
from pathlib import Path

import yaml

from scripts import check_corpus_releases as corpora
from scripts.check_materializer_releases import ReleaseDiscoveryError
from scripts.generate_context_fabric_collection_indexes import (
    CollectionIndex,
    preserve_canonical_verification,
)
from agora_context_fabric.collection_index import CollectionIndexMember

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/corpus-release-updates.yml"
NEW = "c" * 40


def _zip(*versions: str) -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as bundle:
        for number, version in enumerate(versions):
            bundle.writestr(f"d{number}/otype.tf", f"@node\n@version={version}\n\n1-2\tsign\n")
    return stream.getvalue()


def _release(tag: str, asset: str | None = None, data: bytes = b"", **changes) -> dict:
    assets = []
    if asset:
        assets.append({
            "name": asset,
            "size": len(data),
            "digest": "sha256:" + hashlib.sha256(data).hexdigest(),
            "browser_download_url": f"https://example.test/{asset}",
        })
    release = {"tag_name": tag, "draft": False, "prerelease": False, "assets": assets,
               "html_url": f"https://example.test/{tag}"}
    return release | changes


class FakeApi:
    def __init__(self, releases=(), folders=(), files=(), head=NEW):
        self.releases, self.folders, self.files, self.head = releases, folders, files, head

    def list_releases(self, repository):
        return list(self.releases)

    def get_ref(self, repository, tag):
        return {"object": {"type": "commit", "sha": NEW}}

    def directories(self, repository, path, ref):
        return list(self.folders)

    def changed_files(self, repository, base):
        return self.head, {name: "blob" for name in self.files}


class CorpusUpdateTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        shutil.copytree(ROOT / "registry", self.root / "registry")

    def corpus(self, corpus_id):
        return corpora.tracked(self.root)[corpus_id]

    def find(self, corpus_id, api, data=b""):
        return corpora.find_update(corpus_id, api, self.root, fetch=lambda url, size: data)

    def test_every_pinned_corpus_is_tracked(self):
        document = yaml.safe_load((ROOT / "registry/resources.yaml").read_text("utf-8"))
        pinned = {
            item["id"] for item in document["resources"]
            if item["upstream"].get("ref")
            or (item.get("collection") or {}).get("member_index")
            or re.search(r"/\d+\.\d+\.\d+$", item["upstream"].get("tf_path", ""))
        }
        self.assertEqual(set(corpora.tracked(ROOT)), pinned)

    def test_release_moves_only_the_pin_of_its_corpus(self):
        before = (self.root / "registry/resources.yaml").read_text("utf-8")
        old = self.corpus("cuc")["upstream"]
        update = self.find("cuc", FakeApi([_release("v99.0.0")], ["99.0.0"]))
        corpora.apply_update(self.root, update)
        after = (self.root / "registry/resources.yaml").read_text("utf-8")
        self.assertEqual(
            self.corpus("cuc")["upstream"], old | {"ref": NEW, "tf_path": "tf/99.0.0"}
        )
        changed = [
            pair for pair in zip(before.splitlines(), after.splitlines()) if pair[0] != pair[1]
        ]
        self.assertEqual(len(before.splitlines()), len(after.splitlines()))
        self.assertLessEqual(len(changed), 2)

    def test_corpus_without_a_commit_pin_moves_its_dataset_path(self):
        update = self.find(
            "TLHdig-TF", FakeApi([_release("tlhdig-0.3_tf-99.0.0")], ["99.0.0"])
        )
        corpora.apply_update(self.root, update)
        upstream = self.corpus("TLHdig-TF")["upstream"]
        self.assertEqual(upstream["tf_path"], "tf/99.0.0")
        self.assertNotIn("ref", upstream)

    def test_release_without_its_dataset_is_refused(self):
        with self.assertRaisesRegex(ReleaseDiscoveryError, "has no tf/99.0.0"):
            self.find("cuc", FakeApi([_release("v99.0.0")], ["0.4.0"]))

    def test_drafts_prereleases_older_and_unrelated_tags_are_ignored(self):
        releases = [
            _release("v99.0.0", draft=True), _release("v99.0.1", prerelease=True),
            _release("v0.0.1"), _release("native-v99.0.0"), _release("v99.0.0-rc.1"),
        ]
        for corpus_id in ("cuc", "assyrian-royal-inscriptions", "pseudepigrapha"):
            self.assertIsNone(self.find(corpus_id, FakeApi(releases, ["99.0.0"])))

    def test_archive_pin_comes_from_the_checked_download(self):
        for corpus_id, asset, version in (
            ("pseudepigrapha", "tf-99.2.zip", "99.2"),
            ("assyrian-royal-inscriptions", "assyrian-royal-inscriptions-99.2.0.zip", "7.0.0"),
        ):
            data = _zip(version)
            api = FakeApi([_release("v99.2.0", asset, data)])
            corpora.apply_update(self.root, self.find(corpus_id, api, data))
            corpus = self.corpus(corpus_id)
            self.assertEqual(corpus["upstream"]["ref"], NEW)
            self.assertEqual(corpus["acquisition"]["archive"], corpus["acquisition"]["archive"] | {
                "release_tag": "v99.2.0", "asset_name": asset, "version": version,
                "sha256": hashlib.sha256(data).hexdigest(), "compressed_bytes": len(data),
            })

    def test_a_corpus_named_after_its_release_keeps_following_the_release(self):
        for corpus_id, tag, asset, stated in (
            ("iip", "v99.2.0", "iip-tf-corpus.zip", None),
            ("asbp-ninmed", "native-v99.2.0", "ninmed-99.2.0.zip", "0.4.0"),
        ):
            data = _zip(stated) if stated else b"a dataset that states no version"
            update = self.find(corpus_id, FakeApi([_release(tag, asset, data)]), data)
            corpora.apply_update(self.root, update)
            self.assertEqual(
                self.corpus(corpus_id)["acquisition"]["archive"]["version"], "99.2.0"
            )

    def test_branch_corpus_does_not_move_to_another_edition(self):
        api = FakeApi(
            files=["tf/morphgnt-v99.1/otype.tf"],
            folders=["2022", "faithlife-v100.0", "morphgnt-v6.12", "morphgnt-v99.1"],
        )
        corpora.apply_update(self.root, self.find("sblgnt-tf", api))
        self.assertEqual(self.corpus("sblgnt-tf")["upstream"]["tf_path"], "tf/morphgnt-v99.1")

    def test_wrong_archives_are_refused(self):
        data = _zip("99.2")
        good = _release("v99.2.0", "tf-99.2.zip", data)
        undigested = _release("v99.2.0", "tf-99.2.zip", data)
        undigested["assets"][0]["digest"] = None
        two = _zip("99.2", "99.3")
        for release, served, message in (
            (good, data[:-1] + b"x", "published digest"),
            (undigested, data, "no SHA-256 digest"),
            (_release("v99.2.0", "tf-99.2.zip", two), two, "one otype.tf"),
        ):
            with self.subTest(message), self.assertRaisesRegex(ReleaseDiscoveryError, message):
                self.find("pseudepigrapha", FakeApi([release]), served)

    def test_branch_corpus_moves_only_for_new_data(self):
        self.assertIsNone(self.find("aleppo", FakeApi(files=["README.md", "docs/a.tf"])))
        api = FakeApi(files=["tf/1.10/otype.tf"], folders=["1.0", "1.10", "1.9", "bhsa-mapping"])
        corpora.apply_update(self.root, self.find("aleppo", api))
        upstream = self.corpus("aleppo")["upstream"]
        self.assertEqual((upstream["ref"], upstream["tf_path"]), (NEW, "tf/1.10"))

    def test_one_release_pins_all_corpus_editions(self):
        api = FakeApi([_release("edition-v100.0.0"), _release("v99.0.0")])
        corpora.apply_update(self.root, self.find("gothic", api))
        resource = self.corpus("gothic")
        self.assertEqual(resource["release_tracking"]["current_tag"], "v99.0.0")
        self.assertEqual(resource["upstream"]["ref"], NEW)
        self.assertNotIn("tf_path", resource["upstream"])
        self.assertIsNone(self.find("gothic", api))

    def test_collection_moves_its_index_revision_and_generates_it_again(self):
        self.assertIsNone(self.find("bible", FakeApi(files=["README.md"])))
        generated = []
        update = self.find("bible", FakeApi(files=["x/tf/1.0/otype.tf"]))
        corpora.apply_update(
            self.root, update, generate=lambda root, corpus_id: generated.append(corpus_id)
        )
        index = yaml.safe_load((self.root / "registry/collections/bible.yaml").read_text("utf-8"))
        self.assertEqual(index["source_revision"], NEW)
        self.assertEqual(generated, ["bible"])

    def test_a_release_without_the_asset_does_not_hide_an_older_one(self):
        data = _zip("99.1")
        releases = [_release("v99.2.0", "other.zip", data), _release("v99.1.0", "tf-99.1.zip", data)]
        update = self.find("pseudepigrapha", FakeApi(releases), data)
        self.assertEqual(update.version, "99.1.0")

    def test_two_releases_of_the_pinned_dataset_are_not_an_update(self):
        pinned = self.corpus("TLHdig-TF")["upstream"]["tf_path"].rpartition("/")[2]
        releases = [_release(f"tlhdig-{number}_tf-{pinned}") for number in ("0.3", "0.4")]
        self.assertIsNone(self.find("TLHdig-TF", FakeApi(releases)))

    def test_new_commits_without_new_data_keep_the_proposal(self):
        first = self.find("aleppo", FakeApi(files=["tf/1.1/a.tf"], folders=["1.1"]))
        second = self.find(
            "aleppo", FakeApi(files=["README.md", "tf/1.1/a.tf"], folders=["1.1"], head="d" * 40)
        )
        self.assertNotEqual(first.after, second.after)
        self.assertEqual(first.version, second.version)

    def test_verified_members_lose_their_status_at_a_new_revision(self):
        greek = "registry/collections/greek_literature.yaml"
        old = self.root / greek
        member = next(
            item for item in yaml.safe_load(old.read_text("utf-8"))["members"]
            if item["verification"]["status"] == "verified"
        )
        update = self.find("greek_literature", FakeApi(files=["x/tf/1.0/otype.tf"]))
        corpora.apply_update(self.root, update, generate=lambda root, corpus_id: None)
        fresh = CollectionIndexMember(
            id=member["id"], path=member["path"], tf_path=member["tf_path"],
            languages=tuple(member["languages"]),
        )
        index = CollectionIndex("greek_literature", NEW, "complete", (fresh,))
        kept = preserve_canonical_verification(index, yaml.safe_load(old.read_text("utf-8")))
        self.assertNotEqual(kept.members[0].verification_status, "verified")
        self.assertIn("back to `community`", corpora.pr_body(update))

    def test_a_truncated_comparison_counts_as_new_data(self):
        update = self.find("bible", FakeApi(files=[f"{number}.md" for number in range(300)]))
        self.assertEqual(update.version, NEW[:12])

    def test_workflow_isolates_each_corpus(self):
        workflow = yaml.safe_load(WORKFLOW.read_text("utf-8"))
        job = workflow["jobs"]["propose"]
        self.assertFalse(job["strategy"]["fail-fast"])
        self.assertIn("${{ matrix.corpus }}", job["env"]["BRANCH"])
        self.assertEqual(workflow["permissions"], {"contents": "read"})


if __name__ == "__main__":
    unittest.main()
