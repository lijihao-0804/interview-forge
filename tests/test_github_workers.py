"""Separate worker processes for each step, using only synthetic GitHub responses."""
import multiprocessing
import os
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from interview_forge.ai.errors import AIServiceError
from interview_forge.services import github_app as app
from interview_forge.services import github_history, github_mcp, github_runtime
from interview_forge.services import repository_access as access
from tests import test_github_app as demo
from tests.test_github_history import populate


def _step(name, value, sender):
    fx = demo.GithubAppTests()
    fx.setUp()
    try:
        login = "test-browser"
        scope = access.identity(login)
        data = populate(fx)
        with patch.object(github_mcp, "enabled", return_value=True), patch.object(
            github_mcp, "call", side_effect=lambda _, key, args: data[key]
        ):
            if name == "start":
                result = fx.begin(scope)
            elif name == "finish":
                app.complete(scope, value, demo.CODE)
                with fx.assertRaises(ValueError):
                    app.complete(scope, value, demo.CODE)
                result = github_history.history(scope, demo.REPO, demo.SHA, "commit", 1)["entries"][0]["key"]
            elif name == "read":
                _, pin = github_history.read(scope, demo.REPO, demo.SHA, ["src/cache.py#L1"], [value])
                result = access.issue(login, demo.REPO, demo.SHA, pin)
            elif name == "verify":
                access.validate(login, value)
                with fx.assertRaises(AIServiceError):
                    access.local("unrelated-login", value)
                result = value
            elif name == "close":
                access.release(login, value)
                result = value
            else:
                with fx.assertRaises(AIServiceError):
                    access.validate(login, value)
                result = "ok"
            sender.send(result)
    finally:
        fx.doCleanups()
        sender.close()


class WorkerTests(unittest.TestCase):
    def test_direct_service_with_no_launcher_uses_invocation_scope(self):
        name = "ifgh_" + secrets.token_hex(16)
        with patch.object(github_runtime, "_service_name", return_value=name), patch.dict(
            os.environ, IF_SHARED_RUNTIME="1"
        ):
            self.assertNotIn(github_runtime._ENV, os.environ)
            github_runtime._buffer()
            region = github_runtime._mapping
            try:
                with patch.object(github_runtime, "_mapping", None):
                    github_runtime._buffer()
                    self.assertEqual(github_runtime._mapping.name, name)
                    github_runtime._mapping.close()
            finally:
                region.close()
                region.unlink()
                github_runtime._mapping = None

    def test_ephemeral_grants_follow_the_login_across_processes(self):
        ctx = multiprocessing.get_context("spawn")
        with tempfile.TemporaryDirectory() as tmp, patch.dict(
            os.environ, demo.ENV, IF_SHARED_RUNTIME="1", IF_RUNTIME_DIR=tmp
        ), github_runtime.launcher(3):
            value = None
            for name in ("start", "finish", "read", "verify", "close", "deny"):
                with self.subTest(step=name):
                    receiver, sender = ctx.Pipe(duplex=False)
                    worker = ctx.Process(target=_step, args=(name, value, sender))
                    worker.start()
                    sender.close()
                    worker.join(30)
                    if worker.is_alive():
                        worker.terminate()
                        worker.join()
                    self.assertEqual(worker.exitcode, 0)
                    value = receiver.recv()
                    receiver.close()
            self.assertEqual(value, "ok")
            for path in Path(tmp).iterdir():
                self.assertEqual(path.stat().st_size, 0)
