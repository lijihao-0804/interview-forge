"""Offline restore rehearsal. Both groups use only disposable synthetic records."""
import hashlib
import json
import sqlite3
from contextlib import closing

import pytest

from interview_forge.services.auth import AUTH_SCHEMA, LEARNING_OWNER_SCHEMA
from tools.coach_owner_audit import compare
from tools.coach_restore_check import main


def group(folder, *, marker=True, pending=None, revoked=True, tag="a", old_schema=False):
    folder.mkdir()
    auth, learning = folder / "auth.db", folder / "hot100-study.db"
    with closing(sqlite3.connect(auth)) as db, db:
        db.executescript(AUTH_SCHEMA + LEARNING_OWNER_SCHEMA)
        db.execute("INSERT INTO users(id,username,password_hash,created_at) VALUES(1,'Synthetic','dummy','now')")
        db.execute("INSERT INTO learning_db_owners VALUES(1,?)", ("a" * 64,))
        db.execute("INSERT INTO coach_learning_sessions VALUES('sid','subject','cid','grant',?,?,0)",
                   ("now" if revoked else None, "now" if revoked and pending != "remote" else None))
        if pending == "local":
            db.execute("INSERT INTO coach_pending_markers VALUES(1,'invalidated')")
        if old_schema:
            db.execute("DROP TABLE coach_pending_markers")
    with closing(sqlite3.connect(learning)) as db, db:
        db.execute("CREATE TABLE if_learning_owner(singleton INTEGER PRIMARY KEY,binding TEXT)")
        db.execute("INSERT INTO if_learning_owner VALUES(1,?)", (tag * 64,))
        if marker:
            db.execute("CREATE TABLE chat_coach_revocations(digest TEXT PRIMARY KEY)")
            db.execute("INSERT INTO chat_coach_revocations VALUES('invalidated')")
    (folder / "db-manifest.json").write_text(json.dumps([
        {"backup": p.name, "source": source, "category": category,
         "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
        for p, source, category in [(auth, "data/auth.db", "auth DB"),
                                    (learning, "data/users/Synthetic/hot100-study.db", "user DB")]
    ]), encoding="utf8")
    return folder


def test_only_independent_verified_copies_pass(tmp_path, capsys):
    latest, staged = group(tmp_path / "latest"), group(tmp_path / "staged")
    assert compare(latest, staged)["same_prior_snapshot"] == 1
    assert main([latest, staged]) == 0
    assert json.loads(capsys.readouterr().out) == {"passed": True, "files": 1, "markers": 1}
    assert main([latest, latest]) == 1
    assert main([staged]) == 1
    assert main([tmp_path / "missing", staged]) == 1
    (staged / "auth.db-wal").touch()
    assert main([latest, staged]) == 1
    (latest / "auth.db").write_bytes(b"invalid")
    assert main([latest, staged]) == 1
    assert "Synthetic" not in capsys.readouterr().out


@pytest.mark.parametrize("side", [0, 1])
@pytest.mark.parametrize("pending,reason", [("local", "pending_learning_marker"), ("remote", "pending_remote_revoke")])
def test_no_unmirrored_or_undelivered_revocations(tmp_path, capsys, side, pending, reason):
    paths = [group(tmp_path / str(i), pending=pending if i == side else None) for i in range(2)]
    assert main(paths) == 1
    assert json.loads(capsys.readouterr().out) == {"passed": False, "reason": reason}


@pytest.mark.parametrize("change,reason", [
    ({"revoked": False}, "latest_auth_required"),
    ({"marker": False}, "revocations_mismatch"),
    ({"tag": "b"}, "owner_mismatch"),
    ({"old_schema": True}, "unverified_snapshot"),
])
def test_missing_evidence_blocks_reopening(tmp_path, capsys, change, reason):
    assert main([group(tmp_path / "latest"), group(tmp_path / "staged", **change)]) == 1
    assert json.loads(capsys.readouterr().out) == {"passed": False, "reason": reason}
