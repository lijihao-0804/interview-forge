from io import BytesIO
import os
from unittest.mock import patch

import pytest

from tools import practice_runner


def test_numeric_threads_are_bounded_without_mutating_parent_environment():
    with patch.dict(os.environ, {"OPENBLAS_NUM_THREADS": "128", "OMP_NUM_THREADS": "32", "FORGE_QA_SENTINEL": "preserved"}):
        environment = practice_runner._sandbox_environment()
        for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
            assert environment[name] == "1"
        assert "FORGE_QA_SENTINEL" not in environment
        assert os.environ["FORGE_QA_SENTINEL"] == "preserved"
        assert os.environ["OPENBLAS_NUM_THREADS"] == "128"
        assert os.environ["OMP_NUM_THREADS"] == "32"


def test_programs_and_compilers_do_not_inherit_credentials_or_runtime_hooks():
    injected = {key: "synthetic-only" for key in (
        "PATH", "HOME", "LD_PRELOAD", "LD_LIBRARY_PATH", "PYTHONPATH", "PYTHONSTARTUP",
        "JAVA_TOOL_OPTIONS", "JDK_JAVA_OPTIONS", "_JAVA_OPTIONS", "PRACTICE_RUNNER_TOKEN",
        "IF_COACH_TOKEN", "IF_COACH_LEARNING_KEY", "IF_VOICE_SOURCE_KEY",
        "DATABASE_URL", "HTTP_PROXY", "UNRELATED_FUTURE_SETTING",
    )}
    with patch.dict(os.environ, injected):
        environment = practice_runner._sandbox_environment()
        assert set(environment) == {"PATH", "HOME", "TMPDIR", "LANG", "LC_ALL",
            "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
            "VECLIB_MAXIMUM_THREADS"}
        assert "synthetic-only" not in environment.values()
        assert environment["HOME"] == "/work" and environment["PATH"] == "/usr/bin:/bin"
        assert environment["LANG"] == "C.UTF-8"
        assert all(os.environ[name] == value for name, value in injected.items())


def test_bounded_process_receives_fixed_thread_environment(tmp_path):
    class CaptureOnly(Exception):
        pass

    with patch.object(practice_runner.subprocess, "Popen", side_effect=CaptureOnly) as process:
        with pytest.raises(CaptureOnly):
            practice_runner._bounded_run(["not-executed"], stdin_text="", timeout_seconds=3, cpu_seconds=3, workdir=tmp_path)
        assert process.call_args.kwargs["env"]["OPENBLAS_NUM_THREADS"] == "1"
        assert process.call_args.kwargs["env"] == practice_runner._sandbox_environment()
        assert process.call_args.kwargs["start_new_session"] is True
        assert callable(process.call_args.kwargs["preexec_fn"])
    assert practice_runner.PYTHON_TIMEOUT_MS == 3000
    assert practice_runner.JAVA_RUN_TIMEOUT_MS == 3000


def test_stdout_and_stderr_are_drained_if_readers_first_run_after_exit(tmp_path):
    class LateReader:
        def __init__(self, target, args, daemon):
            self.read = lambda: target(*args)

        def start(self):
            pass  # The OS has created the reader; the child exits before it runs.

        def join(self, timeout):
            self.read()

        def is_alive(self):
            return False

    stdout = (b"[1,2,3,6,9,8,7,4,5]\n" * 300)
    with patch.object(practice_runner.subprocess, "Popen") as popen, \
         patch.object(practice_runner.threading, "Timer"), \
         patch.object(practice_runner.threading, "Thread", LateReader):
        proc = popen.return_value
        proc.stdin, proc.stdout, proc.stderr = BytesIO(), BytesIO(stdout), BytesIO(b"diagnostic\n")
        proc.returncode = 0
        result = practice_runner._bounded_run(["example"], stdin_text="", timeout_seconds=3,
                                              cpu_seconds=3, workdir=tmp_path)

    assert result["stdout"] == stdout.decode()
    assert result["stderr"] == "diagnostic\n"
    assert not result["timed_out"] and not result["output_truncated"]
