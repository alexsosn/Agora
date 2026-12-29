from __future__ import annotations

import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_SRC = ROOT / "plugins" / "context-fabric" / "src"
if str(PLUGIN_SRC) not in sys.path:
    sys.path.insert(0, str(PLUGIN_SRC))

from agora_context_fabric.cold_compile import ColdCompileLimitError, ColdCompileSupervisor


class _DiskUsage:
    def __init__(self, free: int):
        self.free = free


class _ImmediateProcess:
    def __init__(self, returncode: int = 0):
        self.returncode = returncode
        self.waited = False
        self.terminated = False
        self.killed = False

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        self.waited = True
        return self.returncode

    def terminate(self):
        self.terminated = True

    def kill(self):
        self.killed = True


class _LiveProcess(_ImmediateProcess):
    def __init__(self):
        super().__init__(0)
        self.returncode = None

    def wait(self, timeout=None):
        self.waited = True
        if self.returncode is None:
            self.returncode = 0
        return self.returncode

    def terminate(self):
        self.terminated = True
        self.returncode = -15

    def kill(self):
        self.killed = True
        self.returncode = -9


class _Clock:
    def __init__(self, values):
        self._values = iter(values)
        self._last = 0.0

    def __call__(self):
        try:
            self._last = float(next(self._values))
        except StopIteration:
            pass
        return self._last


class TerminalObservationSafetyTests(unittest.TestCase):
    @staticmethod
    def _supervisor(*, popen, disk_usage, monotonic=None):
        return ColdCompileSupervisor(
            output_directory=lambda path: path / ".cfm" / "1",
            poll_interval=0,
            terminate_grace_seconds=0,
            popen=popen,
            disk_usage=disk_usage,
            monotonic=monotonic,
            sleep=lambda _seconds: None,
        )

    def test_success_exit_is_rejected_when_final_output_observation_exceeds_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            process = _ImmediateProcess(0)

            def spawn(*_args, **_kwargs):
                cfm = root / ".cfm" / "1"
                cfm.mkdir(parents=True, exist_ok=True)
                (cfm / "payload.bin").write_bytes(b"x" * 101)
                return process

            supervisor = self._supervisor(
                popen=spawn,
                disk_usage=lambda _path: _DiskUsage(free=10_000),
            )
            with self.assertRaises(ColdCompileLimitError) as raised:
                supervisor.run(
                    path=root,
                    logical_name="fixture",
                    features=None,
                    compile_budget_bytes=100,
                    timeout_seconds=60,
                    min_free_bytes=10,
                    cancel_event=threading.Event(),
                )

        self.assertEqual(raised.exception.reason, "compiled-output-budget")
        self.assertGreaterEqual(raised.exception.observed_compiled_bytes, 101)
        self.assertTrue(process.waited)
        self.assertFalse(process.terminated)
        self.assertFalse(process.killed)

    def test_success_exit_is_rejected_when_final_free_space_observation_breaks_reserve(self):
        frees = iter((10_000, 100))
        process = _ImmediateProcess(0)
        supervisor = self._supervisor(
            popen=lambda *_args, **_kwargs: process,
            disk_usage=lambda _path: _DiskUsage(free=next(frees, 100)),
        )
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ColdCompileLimitError) as raised:
                supervisor.run(
                    path=Path(tmp),
                    logical_name="fixture",
                    features=None,
                    compile_budget_bytes=1_000,
                    timeout_seconds=60,
                    min_free_bytes=500,
                    cancel_event=threading.Event(),
                )

        self.assertEqual(raised.exception.reason, "observed-free-space")
        self.assertTrue(process.waited)
        self.assertFalse(process.terminated)
        self.assertFalse(process.killed)

    def test_success_exit_is_rejected_when_final_elapsed_observation_reaches_timeout(self):
        process = _ImmediateProcess(0)
        supervisor = self._supervisor(
            popen=lambda *_args, **_kwargs: process,
            disk_usage=lambda _path: _DiskUsage(free=10_000),
            monotonic=_Clock((0.0, 2.0)),
        )
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ColdCompileLimitError) as raised:
                supervisor.run(
                    path=Path(tmp),
                    logical_name="fixture",
                    features=None,
                    compile_budget_bytes=1_000,
                    timeout_seconds=2.0,
                    min_free_bytes=10,
                    cancel_event=threading.Event(),
                )

        self.assertEqual(raised.exception.reason, "timeout")
        self.assertTrue(process.waited)
        self.assertFalse(process.terminated)
        self.assertFalse(process.killed)

    def test_observation_failure_stops_and_reaps_live_worker_before_propagating(self):
        process = _LiveProcess()
        calls = 0

        def disk_usage(_path):
            nonlocal calls
            calls += 1
            if calls == 1:
                return _DiskUsage(free=10_000)
            raise OSError("simulated observation failure")

        supervisor = self._supervisor(
            popen=lambda *_args, **_kwargs: process,
            disk_usage=disk_usage,
        )
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(OSError, "observation failure"):
                supervisor.run(
                    path=Path(tmp),
                    logical_name="fixture",
                    features=None,
                    compile_budget_bytes=1_000,
                    timeout_seconds=60,
                    min_free_bytes=10,
                    cancel_event=threading.Event(),
                )

        self.assertTrue(process.terminated or process.killed)
        self.assertTrue(process.waited)

    def test_progress_callback_failure_stops_and_reaps_live_worker_before_propagating(self):
        process = _LiveProcess()
        supervisor = self._supervisor(
            popen=lambda *_args, **_kwargs: process,
            disk_usage=lambda _path: _DiskUsage(free=10_000),
        )

        def broken_progress(_observation):
            raise RuntimeError("simulated progress failure")

        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(RuntimeError, "progress failure"):
                supervisor.run(
                    path=Path(tmp),
                    logical_name="fixture",
                    features=None,
                    compile_budget_bytes=1_000,
                    timeout_seconds=60,
                    min_free_bytes=10,
                    cancel_event=threading.Event(),
                    progress=broken_progress,
                )

        self.assertTrue(process.terminated or process.killed)
        self.assertTrue(process.waited)


    def test_explicit_artifact_supervision_observes_owned_output_not_native_source(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            source.mkdir()
            (source / "large.tf").write_bytes(b"x" * 1000)
            stage = root / "staging"
            stage.mkdir()
            output = stage / "opaque"
            process = _ImmediateProcess(0)
            observed_disks = []

            def spawn(command, **_kwargs):
                payload = json.loads(command[command.index("--payload") + 1])
                self.assertEqual(payload["artifact_path"], str(output.resolve()))
                self.assertEqual(payload["path"], str(source))
                output.write_bytes(b"x" * 7)
                return process

            def disk_usage(path):
                observed_disks.append(Path(path))
                return _DiskUsage(free=10_000)

            supervisor = ColdCompileSupervisor(popen=spawn, disk_usage=disk_usage)
            result = supervisor.run(
                path=source, logical_name="fixture", features=["word"],
                artifact_path=output, compile_budget_bytes=10,
                timeout_seconds=60, min_free_bytes=1, cancel_event=threading.Event(),
            )
            self.assertEqual(result.observed_compiled_bytes, 7)
            self.assertTrue(process.waited)
            self.assertTrue(observed_disks)
            self.assertEqual(set(observed_disks), {stage.resolve()})

    def test_explicit_artifact_final_size_includes_partial_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            source.mkdir()
            stage = root / "staging"
            stage.mkdir()
            output = stage / "opaque"
            process = _ImmediateProcess(0)

            def spawn(*_args, **_kwargs):
                output.write_bytes(b"x" * 7)
                (stage / "partial").write_bytes(b"x" * 5)
                return process

            supervisor = ColdCompileSupervisor(
                popen=spawn, disk_usage=lambda _path: _DiskUsage(free=10_000),
            )
            with self.assertRaises(ColdCompileLimitError) as raised:
                supervisor.run(
                    path=source, logical_name="fixture", features=None,
                    artifact_path=output, compile_budget_bytes=10,
                    timeout_seconds=60, min_free_bytes=1, cancel_event=threading.Event(),
                )
            self.assertEqual(raised.exception.reason, "compiled-output-budget")
            self.assertEqual(raised.exception.observed_compiled_bytes, 12)
            self.assertTrue(process.waited)

    def test_explicit_artifact_refuses_nonempty_staging_and_missing_success_output(self):
        from agora_context_fabric.cold_compile import ColdCompileWorkerError
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            source.mkdir()
            stage = root / "staging"
            stage.mkdir()
            other = stage / "other-owner"
            other.write_bytes(b"keep")
            calls = []
            process = _ImmediateProcess(0)

            def spawn(*args, **kwargs):
                calls.append(args)
                return process

            supervisor = ColdCompileSupervisor(
                popen=spawn, disk_usage=lambda _path: _DiskUsage(free=10_000),
            )
            kwargs = dict(
                path=source, logical_name="fixture", features=None,
                artifact_path=stage / "opaque", compile_budget_bytes=10,
                timeout_seconds=60, min_free_bytes=1, cancel_event=threading.Event(),
            )
            with self.assertRaises(ValueError):
                supervisor.run(**kwargs)
            self.assertFalse(calls)
            self.assertEqual(other.read_bytes(), b"keep")
            other.unlink()
            with self.assertRaises(ColdCompileWorkerError):
                supervisor.run(**kwargs)
            self.assertTrue(process.waited)


if __name__ == "__main__":
    unittest.main()
