"""Focused behavioral regressions for the opt-in Rust CF research benchmark.

These tests exercise only the harness's reporting/fail-closed boundary and do
not assert third-party corpus engine semantics.
"""
import unittest
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory


SOURCE = Path(__file__).resolve().parents[1] / "scripts" / "benchmark_rust_context_fabric_rc1.py"
spec = importlib.util.spec_from_file_location("cfbench_research", SOURCE)
benchmark = importlib.util.module_from_spec(spec)
spec.loader.exec_module(benchmark)


MISSING_EMPTY_STRINGS = (
    "FileNotFoundError: [Errno 2] No such file or directory: "
    "'/tmp/bench/legacy/corpus/.cfm/1/features/ellipsis_text_strings.npy'"
)


class BenchmarkHarnessTests(unittest.TestCase):
    def test_classify_only_missing_cache_of_actually_empty_tf_feature(self):
        with TemporaryDirectory() as temp:
            corpus = Path(temp)
            (corpus / "resource_name.tf").write_text("@node\n@valueType=str\n\n")
            missing = (
                f"FileNotFoundError: [Errno 2] No such file or directory: "
                f"'{corpus}/.cfm/1/features/resource_name_strings.npy'"
            )
            assert benchmark.known_legacy_warm_cache_failure("legacy", 1, missing, corpus)
            assert not benchmark.known_legacy_warm_cache_failure("rust", 1, missing, corpus)
            assert not benchmark.known_legacy_warm_cache_failure("legacy", 0, missing, corpus)
            assert not benchmark.known_legacy_warm_cache_failure(
                "legacy", 1, missing.replace("FileNotFoundError", "PermissionError"), corpus
            )
            (corpus / "resource_name.tf").write_text("@node\n@valueType=str\n\n1\tvalue\n")
            assert not benchmark.known_legacy_warm_cache_failure("legacy", 1, missing, corpus)
            (corpus / "resource_name.tf").unlink()
            assert not benchmark.known_legacy_warm_cache_failure("legacy", 1, missing, corpus)
            (corpus / "other.tf").write_text("@node\n@valueType=str\n\n")
            assert not benchmark.known_legacy_warm_cache_failure(
                "legacy", 1, missing.replace("resource_name", "../other"), corpus
            )

    def test_per_engine_attempts_preserve_gaps_without_inventing_warm_numbers(self):
        attempts = [
            {"iteration": 0, "status": "ok", "metrics": {
                "load_seconds": 10.0,
                "peak_rss_mib": 800.0,
                "lookup_10000_median_seconds": 0.1,
                "search_50_median_seconds": 0.2,
            }},
            {"iteration": 1, "status": "known_upstream_failure"},
            {"iteration": 2, "status": "ok", "metrics": {
                "load_seconds": 0.5,
                "peak_rss_mib": 200.0,
                "lookup_10000_median_seconds": 0.05,
                "search_50_median_seconds": 0.06,
            }}
        ]
        out = benchmark.summarize_attempts(attempts)
        assert out["cold"]["load_seconds"] == 10
        assert out["warm_median"]["load_seconds"] == 0.5
        assert out["warm_n"] == 1
        assert out["known_failures"] == 1
    
    def test_warm_cache_missing_does_not_get_fabricated_statistics(self):
        out = benchmark.summarize_attempts([
            {"iteration": 0, "status": "ok", "metrics": {
                "load_seconds": 10.0, "peak_rss_mib": 100.0,
                "lookup_10000_median_seconds": 0.1,
                "search_50_median_seconds": 0.2,
            }},
            {"iteration": 1, "status": "known_upstream_failure"},
            {"iteration": 2, "status": "known_upstream_failure"},
        ])
        assert out["warm_n"] == 0
        assert out["warm_median"] is None
        assert out["known_failures"] == 2


class RustMcpProbeTests(unittest.TestCase):
    def test_exact_native_count_guard_rejects_truncation_and_error_payloads(self):
        from scripts.probe_rust_cfabric_mcp import require_exact_count
        expected = 27770
        require_exact_count({"total_count": expected, "template": "word"}, expected)
        for payload in (
            {"total_count": 10000},
            {"total_count": expected, "error": "failed"},
            {"total_count": str(expected)},
            {"total_count": float(expected)},
            {"total_count": True},
            {},
        ):
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    require_exact_count(payload, expected)

    def test_native_otype_oracle_reads_word_range_not_search_result(self):
        from scripts.probe_rust_cfabric_mcp import native_word_count
        with TemporaryDirectory() as temp:
            path = Path(temp) / "otype.tf"
            path.write_text("@node\n@valueType=str\n\n1-5\tsign\n6-8\tword\n", encoding="utf-8")
            self.assertEqual(native_word_count(path), 3)
            path.write_text("@node\n\n1-5\tsign\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                native_word_count(path)
            path.write_text("@node\n\n1-5\tsign\n5-8\tword\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                native_word_count(path)

    def test_statistics_guard_requires_full_distribution(self):
        from scripts.probe_rust_cfabric_mcp import require_full_statistics
        payload = {"total_count": 3, "nodes": {"0_word": {
            "type": "word", "count": 3,
            "distributions": {"otype": [{"value": "word", "count": 3}]},
        }}}
        require_full_statistics(payload, 3)
        import copy
        for key in ("count", "distributions"):
            truncated = copy.deepcopy(payload)
            if key == "count":
                truncated["nodes"]["0_word"]["count"] = 2
            else:
                truncated["nodes"]["0_word"]["distributions"]["otype"][0]["count"] = 2
            with self.subTest(key=key), self.assertRaises(ValueError):
                require_full_statistics(truncated, 3)

    def test_csv_guard_rejects_duplicate_wrong_and_missing_node_ids(self):
        from scripts.probe_rust_cfabric_mcp import verify_csv_export
        with TemporaryDirectory() as temp:
            path = Path(temp) / "words.csv"
            payload = {"file_path": str(path), "total_count": 3, "rows_written": 3}
            header = "node0_node,node0_otype,node0_text,node0_section_ref\n"
            expected = {6, 7, 8}
            path.write_text(header + "6,word,a,r\n7,word,b,r\n8,word,c,r\n", encoding="utf-8")
            self.assertEqual(verify_csv_export(path, payload, expected), 3)
            for rows in (
                "6,word,a,r\n7,word,b,r\n7,word,b,r\n",
                "6,word,a,r\n7,word,b,r\n9,word,c,r\n",
                "6,word,a,r\n7,word,b,r\n",
                "6,sign,a,r\n7,word,b,r\n8,word,c,r\n",
            ):
                path.write_text(header + rows, encoding="utf-8")
                with self.subTest(rows=rows), self.assertRaises(ValueError):
                    verify_csv_export(path, payload, expected)
