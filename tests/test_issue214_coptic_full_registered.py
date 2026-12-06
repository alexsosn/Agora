"""RED-first contract for composed registered real Coptic #214 acceptance.

This static contract is intentionally insufficient alone: the corresponding
GitHub Actions job must run and check the full real source and MCP lifecycle.
"""
from __future__ import annotations

from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/coptic-registered-full-source.yml"
ACCEPTANCE = ROOT / "tests/live_issue214_full_coptic.py"
UPSTREAM_COMMIT = "3ac067f1709a0012daf39ea8da2fac79980176a5"


class RegisteredCopticFullSourceAcceptanceContract(unittest.TestCase):
    def test_full_source_workflow_uses_registered_automatic_acquisition(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("python scripts/agora_materialize_registered.py", workflow)
        self.assertIn("--plugin copticscriptorium-tf", workflow)
        self.assertIn("--materializer copticscriptorium-text-fabric", workflow)
        self.assertIn("--sandbox required", workflow)
        command = workflow.split(
            "python scripts/agora_materialize_registered.py", 1
        )[1].split("\n      - name:", 1)[0]
        self.assertNotIn("--source ", command,
                         "registered invocation must acquire remote Git automatically")
        self.assertIn("--approve-code-execution", workflow)
        self.assertIn('assert plugin["repository"] == "alexsosn/CopticScriptorium-TF"', workflow)
        self.assertIn('re.fullmatch(r"[0-9a-f]{40}", plugin["ref"])', workflow)
        self.assertIn("tests/live_issue214_full_coptic.py", workflow)
        self.assertIn("timeout-minutes: 75", workflow)
        self.assertIn("/usr/bin/time -v", workflow)
        self.assertIn("if: always()", workflow)
        self.assertIn("github.event.pull_request.head.sha || github.sha", workflow)

    def test_full_source_runner_preflights_pinned_tf_before_expensive_acquisition(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("text-fabric==13.1.0", workflow)
        self.assertIn("python -m tests.live_issue214_full_coptic", workflow)
        self.assertIn("from tf.fabric import Fabric", workflow)
        self.assertLess(
            workflow.index("text-fabric==13.1.0"),
            workflow.index("Full registered automatic pinned Git acquisition"),
        )
        self.assertLess(
            workflow.index("from tf.fabric import Fabric"),
            workflow.index("Full registered automatic pinned Git acquisition"),
        )

    def test_full_source_ci_does_not_cancel_unrelated_main_or_manual_runs(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertIn("github.event_name == 'pull_request'", workflow)
        self.assertIn("github.run_id", workflow)
        self.assertIn("github.run_attempt", workflow)
        self.assertIn("cancel-in-progress: ${{ github.event_name == 'pull_request' }}", workflow)

    def test_mcp_call_helper_keeps_tool_name_distinct_from_corpus_name(self):
        # install_local_corpus requires a name= keyword. The adapter must
        # not itself have a positional parameter named name.
        import ast

        source = ACCEPTANCE.read_text(encoding="utf-8")
        module = ast.parse(source)
        funcs = [node for node in ast.walk(module)
                 if isinstance(node, ast.AsyncFunctionDef) and node.name == "call"]
        self.assertEqual(len(funcs), 1)
        self.assertEqual(funcs[0].args.args[0].arg, "tool_name")
        self.assertIn('name="Full registered Coptic pinned TT acceptance"', source)

    def test_full_corpus_load_has_bounded_server_and_client_compile_windows(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        source = ACCEPTANCE.read_text(encoding="utf-8")
        self.assertIn("timeout-minutes: 30", workflow)
        self.assertIn('tool_name == "load_corpus"', source)
        self.assertIn("timedelta(minutes=20)", source)
        self.assertIn("max_compile_minutes=18", source)
        self.assertIn('"stage": "context-fabric-preflight"', source)

    def test_count_oracle_rejects_truncation_and_invalid_response(self):
        # Exercise the actual verifier helper without importing the live
        # materializer's optional dependencies.
        import ast

        module = ast.parse(ACCEPTANCE.read_text(encoding="utf-8"))
        helper = next(node for node in module.body
                      if isinstance(node, ast.FunctionDef)
                      and node.name == "assert_query_count")
        namespace = {}
        exec(compile(ast.Module(body=[helper], type_ignores=[]),
                     str(ACCEPTANCE), "exec"), namespace)
        check = namespace["assert_query_count"]
        expected = 2_394_354
        valid = {"template": "word", "total_count": expected}
        check(valid, "word", expected)
        for response in (
            None, [],
            {**valid, "error": "failed"},
            {**valid, "template": "phrase"},
            {**valid, "total_count": 10_000},
            {**valid, "total_count": str(expected)},
            {**valid, "total_count": float(expected)},
            {**valid, "total_count": True},
            {"template": "word"},
        ):
            with self.subTest(response=response), self.assertRaises(AssertionError):
                check(response, "word", expected)

    def test_verifier_asserts_real_provenance_complete_native_tf_and_cfabric(self):
        source = ACCEPTANCE.read_text(encoding="utf-8")
        self.assertIn('receipt["plugin"]["commit"] == plugin["ref"]', source)
        for marker in (
            UPSTREAM_COMMIT,
            '"git"',
            '"sparse_patterns"',
            "2_628",
            "2_394_354",
            '"otype.tf"',
            '"oslots.tf"',
            '"otext.tf"',
            "Fabric(",
            "install_local_corpus",
            "prepare_corpus",
            "load_corpus",
            "search",
            "unload_corpus",
            "remove_cached_corpus",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, source)


if __name__ == "__main__":
    unittest.main()
