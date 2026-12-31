from __future__ import annotations

import asyncio
import os
import sys
import unittest
from types import SimpleNamespace
from datetime import datetime, timezone
from unittest.mock import patch

from scripts.check_plugin_releases import tracked_pins
from scripts.smoke_mcp_plugin import (
    ROOT,
    SMOKE_CASES,
    SmokePhaseError,
    _exercise_session,
    build_error_report,
    build_trace_metadata,
    load_plugin_launch,
    smoke_plugin,
)


PINS = {
    plugin_id: f"{pin.requirement}=={pin.version}"
    for plugin_id, pin in tracked_pins(ROOT).items()
}


class MCPSmokeHarnessTests(unittest.TestCase):
    def test_smoke_cases_cover_all_v01_plugins(self):
        self.assertEqual(
            set(SMOKE_CASES),
            {"context-fabric", "perseus", "sefaria", "sedra", "cal", "ontotf", "simtho", "sefaria-developers"},
        )
        self.assertEqual(
            SMOKE_CASES["context-fabric"].expected_tools,
            {
                "list_available_corpora",
                "describe_available_corpus",
                "list_collection_members",
                "prepare_corpus",
                "load_corpus",
            },
        )
        self.assertEqual(
            SMOKE_CASES["perseus"].expected_tools,
            {
                "get_passage",
                "search_perseus",
                "find_author_names",
                "get_work_resources",
                "get_scaife_library_metadata",
            },
        )
        self.assertEqual(
            SMOKE_CASES["sefaria"].expected_tools,
            {"get_text", "specific_keyword_search", "semantic_search", "get_links_between_texts", "search_in_book", "get_english_translations"},
        )
        self.assertEqual(
            SMOKE_CASES["sedra"].expected_tools,
            {"lookup_word", "get_lexeme"},
        )
        self.assertEqual(
            SMOKE_CASES["cal"].expected_tools,
            {
                "cal_lexicon_lookup",
                "cal_text_page",
                "cal_token_analysis",
                "cal_bibliography_lemma",
                "cal_bibliography_recent",
                "cal_convert_script",
            },
        )

    def test_loader_uses_exact_generated_codex_stdio_commands(self):
        context_fabric = load_plugin_launch("context-fabric")
        self.assertEqual(context_fabric.command, "uv")
        self.assertEqual(
            context_fabric.args,
            (
                "run",
                "--locked",
                "--project",
                ".",
                "agora-context-fabric-mcp",
                "--plugin-root",
                ".",
            ),
        )
        self.assertEqual(context_fabric.cwd, ROOT / "plugins/context-fabric")

        perseus = load_plugin_launch("perseus")
        self.assertEqual(perseus.command, "uvx")
        self.assertEqual(
            perseus.args,
            (
                "--constraint",
                "runtime-constraints.txt",
                "--from",
                PINS["perseus"],
                "--with",
                'cryptography<43; platform_system == "Darwin" and platform_machine == "x86_64"',
                "perseus-mcp",
            ),
        )
        self.assertEqual(perseus.cwd, ROOT / "plugins/perseus")

        sefaria = load_plugin_launch("sefaria")
        self.assertEqual(sefaria.command, "uvx")
        self.assertEqual(
            sefaria.args,
            (
                "--constraint",
                "runtime-constraints.txt",
                "--from",
                PINS["sefaria"],
                "--with",
                "mcp>=1.17,<2",
                "mcp-proxy",
                "--transport",
                "streamablehttp",
                "https://chat.sefaria.org/mcp",
            ),
        )
        self.assertEqual(sefaria.cwd, ROOT / "plugins/sefaria")

        sedra = load_plugin_launch("sedra")
        self.assertEqual(sedra.command, "uv")
        self.assertEqual(sedra.cwd, ROOT / "plugins/sedra")
        self.assertEqual(load_plugin_launch("sefaria-developers").cwd, ROOT / "plugins/sefaria-developers")
        self.assertEqual(
            sedra.args,
            ("run", "--locked", "--project", ".", "agora-sedra-mcp"),
        )

    def test_real_lookup_specs_are_small_and_deterministic(self):
        self.assertEqual(
            SMOKE_CASES["context-fabric"].tool_call,
            ("list_available_corpora", {"query": "Ugaritic"}),
        )
        self.assertEqual(
            SMOKE_CASES["perseus"].tool_call,
            ("find_author_names", {"query": "Homer", "limit": 1}),
        )
        self.assertEqual(
            SMOKE_CASES["sefaria"].tool_call,
            (
                "get_text",
                {"reference": "Genesis 1:1"},
            ),
        )
        self.assertEqual(
            SMOKE_CASES["sedra"].tool_call,
            ("lookup_word", {"query": "ܐܒܪܐ"}),
        )
        self.assertEqual(
            SMOKE_CASES["cal"].tool_call,
            ("cal_lexicon_lookup", {"query": "br", "lemma_key": "br N"}),
        )

    def test_cal_loader_runs_exact_generated_pinned_upstream_stdio(self):
        launch = load_plugin_launch("cal")
        pin = (ROOT / "plugins/cal/runtime-constraints.txt").read_text(encoding="utf-8").strip()
        self.assertEqual(launch.command, "uvx")
        self.assertEqual(
            launch.args,
            ("--constraint", "runtime-constraints.txt", "--from", pin, "cal-mcp"),
        )
        self.assertEqual(launch.cwd, ROOT / "plugins/cal")

    def test_cal_forwards_workflow_smoke_budget_to_stdio_child(self):
        def capture_child(parameters):
            self.assertEqual(parameters.env, {"CAL_MCP_LIVE_SMOKE_MAX_ATTEMPTS": "25"})
            raise RuntimeError("captured CAL launch")

        modules = {
            "mcp": SimpleNamespace(ClientSession=object, StdioServerParameters=SimpleNamespace),
            "mcp.client.stdio": SimpleNamespace(stdio_client=capture_child),
        }
        with (
            patch.dict(sys.modules, modules),
            patch.dict(os.environ, {"CAL_MCP_LIVE_SMOKE_MAX_ATTEMPTS": "25"}),
            self.assertRaisesRegex(RuntimeError, "captured CAL launch"),
        ):
            asyncio.run(smoke_plugin("cal", check_id="mcp-live/cal-codex"))

    def test_cal_live_check_requires_found_status_and_provenance(self):
        class FakeSession:
            def __init__(self, value):
                self.value = value
                self.calls = 0

            async def initialize(self):
                return SimpleNamespace()

            async def list_tools(self):
                return SimpleNamespace(
                    tools=[SimpleNamespace(name=name) for name in SMOKE_CASES["cal"].expected_tools]
                )

            async def call_tool(self, name, *, arguments):
                self.calls += 1
                self_name, self_args = SMOKE_CASES["cal"].tool_call
                assert name == self_name
                assert arguments == self_args
                return SimpleNamespace(
                    is_error=False,
                    structured_content=self.value,
                    content=[],
                )

        async def exercise(value):
            session = FakeSession(value)
            await _exercise_session(
                session, "cal", SMOKE_CASES["cal"],
                startup_only=False, root=ROOT,
            )
            self.assertEqual(session.calls, 1)

        valid_provenance = {
            "source": "CAL",
            "source_url": "https://cal.huc.edu/cal_entry_web.php?lemma=br",
            "retrieved_at": "2026-10-12T12:00:00+00:00",
        }
        valid_entry = {"lemma": {"lemma_key": "br N", "headwords": ["br"]}}
        asyncio.run(exercise({
            "status": "found", "entry": valid_entry, "provenance": valid_provenance,
        }))
        for bad, expected_error in (
            ({"status": "found", "provenance": valid_provenance}, "requested lemma entry"),
            ({"status": "found", "entry": None, "provenance": valid_provenance}, "requested lemma entry"),
            ({"status": "found", "entry": {}, "provenance": valid_provenance}, "requested lemma entry"),
            ({"status": "found", "entry": {"lemma": {"lemma_key": "wrong N", "headwords": ["wrong"]}}, "provenance": valid_provenance}, "requested lemma entry"),
            ({"status": "found", "entry": {"lemma": {"lemma_key": "br N", "headwords": []}}, "provenance": valid_provenance}, "nonempty lexical headwords"),
            ({"status": "found", "entry": {"lemma": {"lemma_key": "br N", "headwords": [""]}}, "provenance": valid_provenance}, "nonempty lexical headwords"),
            ({"status": "not_found", "entry": valid_entry, "provenance": valid_provenance}, "was not found"),
        ):
            with self.subTest(bad=bad), self.assertRaisesRegex(SmokePhaseError, expected_error):
                asyncio.run(exercise(bad))
        for bad_provenance, expected_error in (
            ({}, "upstream CAL provenance"),
            ({"source": "CAL"}, "source_url"),
            ({**valid_provenance, "source_url": ""}, "source_url"),
            ({**valid_provenance, "source_url": "http://cal.huc.edu/"}, "invalid CAL source_url"),
            ({**valid_provenance, "source_url": "https://cal.huc.edu.evil.example/"}, "invalid CAL source_url"),
            ({**valid_provenance, "retrieved_at": ""}, "retrieved_at"),
            ({**valid_provenance, "retrieved_at": "not-a-timestamp"}, "invalid retrieved_at"),
            ({**valid_provenance, "retrieved_at": "2026-10-12T12:00:00"}, "lacks timezone"),
        ):
            with self.subTest(provenance=bad_provenance), self.assertRaisesRegex(
                SmokePhaseError, expected_error
            ):
                asyncio.run(exercise({
                    "status": "found", "entry": valid_entry, "provenance": bad_provenance,
                }))

    def test_loader_rejects_non_stdio_or_mismatched_configs(self):
        with self.assertRaises(KeyError):
            load_plugin_launch("not-a-plugin")

    def test_trace_metadata_binds_report_to_check_run_revision_runtime_and_launch(self):
        env = {
            "GITHUB_SERVER_URL": "https://github.com",
            "GITHUB_REPOSITORY": "alexsosn/Agora",
            "GITHUB_RUN_ID": "123456789",
            "GITHUB_RUN_ATTEMPT": "2",
            "GITHUB_SHA": "a" * 40,
        }
        checked_at = datetime(2026, 9, 5, 12, 34, 56, tzinfo=timezone.utc)
        launch = load_plugin_launch("perseus")

        trace = build_trace_metadata(
            "perseus",
            launch=launch,
            env=env,
            checked_at=checked_at,
        )

        self.assertEqual(trace["check_id"], "mcp-live/perseus-codex")
        self.assertEqual(trace["checked_at"], "2026-09-05T12:34:56Z")
        self.assertEqual(trace["client"], "codex")
        self.assertEqual(trace["transport"], "stdio")
        self.assertEqual(trace["agora_revision"], "a" * 40)
        self.assertEqual(trace["github"]["repository"], "alexsosn/Agora")
        self.assertEqual(trace["github"]["run_id"], "123456789")
        self.assertEqual(trace["github"]["run_attempt"], "2")
        self.assertEqual(
            trace["github"]["run_url"],
            "https://github.com/alexsosn/Agora/actions/runs/123456789",
        )
        self.assertTrue(trace["runtime"]["python"])
        self.assertTrue(trace["runtime"]["platform"])
        self.assertIn("mcp_sdk", trace["runtime"])
        self.assertEqual(trace["launch"]["command"], "uvx")
        self.assertEqual(trace["launch"]["args"], list(launch.args))
        self.assertEqual(trace["launch"]["cwd"], "plugins/perseus")
        self.assertEqual(trace["verification_inputs"]["source"]["revision"], "self")
        self.assertIn(PINS["perseus"], trace["verification_inputs"]["resolution"])

    def test_trace_metadata_remains_useful_outside_github_actions(self):
        trace = build_trace_metadata(
            "sedra",
            launch=load_plugin_launch("sedra"),
            env={},
            checked_at=datetime(2026, 9, 5, tzinfo=timezone.utc),
        )
        self.assertEqual(trace["check_id"], "mcp-live/sedra-codex")
        self.assertIsNone(trace["github"]["run_id"])
        self.assertIsNone(trace["github"]["run_url"])
        self.assertTrue(trace["agora_revision"])
        self.assertEqual(trace["launch"]["cwd"], "plugins/sedra")

    def test_error_report_keeps_same_trace_envelope(self):
        env = {
            "GITHUB_SERVER_URL": "https://github.com",
            "GITHUB_REPOSITORY": "alexsosn/Agora",
            "GITHUB_RUN_ID": "987654321",
            "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_SHA": "b" * 40,
        }
        report = build_error_report(
            "context-fabric",
            RuntimeError("synthetic failure"),
            launch=load_plugin_launch("context-fabric"),
            env=env,
            checked_at=datetime(2026, 9, 5, 13, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(report["status"], "error")
        self.assertEqual(report["check_id"], "mcp-live/context-fabric-codex")
        self.assertEqual(report["agora_revision"], "b" * 40)
        self.assertEqual(report["github"]["run_id"], "987654321")
        self.assertEqual(report["checked_at"], "2026-09-05T13:00:00Z")
        self.assertEqual(report["error"], "RuntimeError: synthetic failure")

    def test_simtho_live_smoke_is_manual_only(self):
        workflow = (ROOT / ".github/workflows/simtho-mcp-smoke.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("workflow_dispatch:", workflow)
        self.assertNotIn("\n  push:", workflow)
        self.assertNotIn("\n  pull_request", workflow)
        self.assertNotIn("\n  schedule:", workflow)
        self.assertIn("mcp-live/simtho-codex", workflow)
        self.assertIn("mcp-smoke-simtho.json", workflow)


if __name__ == "__main__":
    unittest.main()


class SefariaContract(unittest.TestCase):
    def test_examples(self):
        from scripts.smoke_mcp_plugin import SEFARIA_EXAMPLES, check_sefaria_examples

        tools = [SimpleNamespace(name=name, input_schema={"properties": {k: {} for k in args}})
                 for name, args in SEFARIA_EXAMPLES.items()]
        check_sefaria_examples(tools + [SimpleNamespace(name="future", input_schema={})])
        tools[0].input_schema["required"] = ["edition"]
        with self.assertRaisesRegex(RuntimeError, "get_text.*edition"):
            check_sefaria_examples(tools)
        tools[0].input_schema = {}
        with self.assertRaisesRegex(RuntimeError, "get_text.*reference"):
            check_sefaria_examples(tools)
