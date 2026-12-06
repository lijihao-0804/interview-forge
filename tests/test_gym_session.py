"""Unit tests for per-account gym session storage helpers."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from interview_forge.services import gym_session


class GymSessionStorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.session_patch = patch.object(gym_session, "SESSION_DIR", root / "sessions")
        self.run_patch = patch.object(gym_session, "RUN_DIR", root / "sessions" / "login-runs")
        self.session_patch.start()
        self.run_patch.start()
        self.addCleanup(self.session_patch.stop)
        self.addCleanup(self.run_patch.stop)
        self.addCleanup(self.tmp.cleanup)

    def test_missing_session_status(self) -> None:
        status = gym_session.session_status("alice")
        self.assertFalse(status["configured"])
        self.assertFalse(status["has_session"])
        self.assertEqual(status["expires"], "missing")

    def test_saved_state_is_detected_and_deletable(self) -> None:
        path = gym_session.storage_path("alice")
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({
            "cookies": [
                {"name": "CASTGC", "domain": ".nju.edu.cn", "expires": -1},
                {"name": "MOD_AUTH_CAS", "domain": "ggtypt.nju.edu.cn", "expires": -1},
            ],
            "origins": [],
        }), encoding="utf-8")
        gym_session._write_json(gym_session.meta_path("alice"), {
            "account_masked": "156****0804",
            "last_checked_at": "2026-12-07T00:00:00+08:00",
            "last_check_ok": True,
        })
        status = gym_session.session_status("alice")
        self.assertTrue(status["configured"])
        self.assertTrue(status["has_session"])
        self.assertTrue(status["valid"])
        self.assertEqual(status["expires"], "session-only")
        self.assertEqual(status["account_masked"], "156****0804")
        deleted = gym_session.delete_session("alice")
        self.assertFalse(deleted["has_session"])
        self.assertFalse(path.exists())

    def test_submit_code_rejects_invalid_session_id(self) -> None:
        with self.assertRaises(ValueError):
            gym_session.submit_code("../../bad", "123456")
