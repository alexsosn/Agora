"""Joint smoke guard tests: reject unsupported mapping/source before native query."""
import asyncio
import unittest
from types import SimpleNamespace

from scripts.smoke_ontotf_context_fabric import (
    SOURCE_REVISION, TARGET, select_mapping, check_source, build_template, call, prepare_source,
)


class OntoTFContextFabricSmokeTests(unittest.TestCase):
    def mapping(self):
        return {
            "corpus": "extrabiblical", "source": "ETCBC/extrabiblical",
            "corpus_version": "0.2", "kind": "value", "node": "word",
            "feature": "sp", "value": "subs", "relation": "exact",
            "scope": "category", "target": TARGET,
            "evidence": "https://github.com/ETCBC/extrabiblical/tree/" + SOURCE_REVISION,
        }

    def test_call_does_not_depend_on_sdk_timeout_units(self):
        class Session:
            async def call_tool(self, tool, *, arguments):
                return SimpleNamespace(is_error=False, structured_content={"ok": True})

        self.assertEqual(asyncio.run(call(Session(), "ontotf", "lookup", {}, timeout=1)),
                         {"ok": True})

        class SlowSession:
            async def call_tool(self, tool, *, arguments):
                await asyncio.sleep(10)

        with self.assertRaises(TimeoutError):
            asyncio.run(call(SlowSession(), "ontotf", "lookup", {}, timeout=0.01))

    def test_cold_prepare_refreshes_then_checks_pinned_revision(self):
        row = self.mapping()
        calls = []
        class Session:
            async def call_tool(self, tool, *, arguments):
                calls.append((tool, arguments))
                return SimpleNamespace(is_error=False, structured_content={
                    "resource_id": "extrabiblical", "version": "0.2",
                    "source_revision": SOURCE_REVISION, "logical_name": "extrabiblical@0.2",
                    "modules": [], "source_revision_verified": True,
                })
        pinned = asyncio.run(prepare_source(Session(), row))
        self.assertEqual(calls, [("prepare_corpus", {
            "resource_id": "extrabiblical", "version": "0.2", "source_mode": "require-fresh",
        })])
        self.assertEqual(pinned, {"resource_id": "extrabiblical", "version": "0.2",
                                  "source_revision": SOURCE_REVISION})

        class ChangedSource:
            async def call_tool(self, tool, *, arguments):
                return SimpleNamespace(is_error=False, structured_content={
                    "resource_id": "extrabiblical", "version": "0.2",
                    "source_revision": "a" * 40, "logical_name": "extrabiblical@0.2",
                    "modules": [], "source_revision_verified": True,
                })
        with self.assertRaises(RuntimeError):
            asyncio.run(prepare_source(ChangedSource(), row))

    def test_selects_returned_exact_native_selector(self):
        row = self.mapping()
        proper = {**row, "value": "nmpr"}
        self.assertEqual(select_mapping({"mappings": [proper, row], "next_offset": None}), row)
        self.assertEqual(build_template(row), "word sp=subs")

    def test_rejects_missing_or_incompatible_evidence_and_unfinished_page(self):
        row = self.mapping()
        for changed in (
            {"corpus_version": "0.3"}, {"source": "Other/repo"}, {"evidence": None},
            {"evidence": "https://github.com/ETCBC/extrabiblical/tree/master"},
            {"scope": "entity-candidate"}, {"relation": "related"}, {"value": "subs|nmpr"},
        ):
            with self.subTest(changed=changed), self.assertRaises(RuntimeError):
                select_mapping({"mappings": [{**row, **changed}], "next_offset": None})
        for result in (
            {"mappings": [], "next_offset": None},
            {"mappings": [row, row], "next_offset": None},
            {"mappings": [row], "next_offset": 1},
        ):
            with self.subTest(result=result), self.assertRaises(RuntimeError):
                select_mapping(result)

    def test_rejects_wrong_loaded_source(self):
        row = self.mapping()
        loaded = {"resource_id": "extrabiblical", "version": "0.2",
                  "source_revision": SOURCE_REVISION, "logical_name": "extrabiblical@0.2",
                  "modules": []}
        self.assertEqual(check_source(loaded, row), loaded["logical_name"])
        for changed in (
            {"version": "0.3"}, {"source_revision": "a" * 40},
            {"resource_id": "bhsa"}, {"logical_name": ""}, {"modules": ["overlay"]},
        ):
            with self.subTest(changed=changed), self.assertRaises(RuntimeError):
                check_source({**loaded, **changed}, row)


if __name__ == "__main__":
    unittest.main()
