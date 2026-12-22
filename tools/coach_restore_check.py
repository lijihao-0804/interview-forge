"""Read-only Coach restore gate. Use two isolated IF backup groups, never live DBs."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

from tools.coach_owner_audit import digest, offline, verified_files


class Blocked(Exception):
    """Only constant, non-identifying reasons may be exposed on the CLI."""


def _isolated(path):
    if any(Path(str(path) + suffix).exists() for suffix in ("-wal", "-shm", "-journal")):
        raise Blocked("not_offline")


def _state(auth_path, files):
    _isolated(auth_path)
    with offline(auth_path) as auth:
        if auth.execute("PRAGMA quick_check").fetchall() != [("ok",)] or auth.execute(
                "PRAGMA foreign_key_check").fetchone():
            raise Blocked("auth_integrity")
        # Missing queues are not evidence of successful delivery.
        if auth.execute("SELECT 1 FROM coach_pending_markers LIMIT 1").fetchone():
            raise Blocked("pending_learning_marker")
        if auth.execute("SELECT 1 FROM coach_learning_sessions "
                        "WHERE revoked_at IS NOT NULL AND delivered_at IS NULL LIMIT 1").fetchone():
            raise Blocked("pending_remote_revoke")
        owners = {name: (tag, snapshot) for name, tag, snapshot in auth.execute(
            """SELECT u.username,o.binding,a.snapshot FROM users u
               LEFT JOIN learning_db_owners o ON o.user_id=u.id
               LEFT JOIN learning_db_admissions a ON a.user_id=u.id""")}
        # Require the current auth snapshot, including disabled/deleted identities,
        # grants, profile revisions, remote receipts and session credentials.
        fingerprint = digest(auth)
    if owners.keys() != files.keys():
        raise Blocked("incomplete_group")
    markers = {}
    for name, path in files.items():
        _isolated(path)
        tag, snapshot = owners[name]
        with offline(path) as db:
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if tag and not snapshot:
                if db.execute("SELECT singleton,binding FROM if_learning_owner").fetchall() != [(1, tag)]:
                    raise Blocked("owner_mismatch")
            elif not tag and snapshot:
                if "if_learning_owner" in tables or digest(db).hex() != snapshot:
                    raise Blocked("admission_mismatch")
            else:
                raise Blocked("missing_or_ambiguous_owner")
            markers[name] = ({r[0] for r in db.execute("SELECT digest FROM chat_coach_revocations")}
                             if "chat_coach_revocations" in tables else set())
    return fingerprint, markers


def check(latest: Path, candidate: Path) -> dict:
    if latest.samefile(candidate):
        raise Blocked("independent_snapshot_required")
    current, original = verified_files(latest)
    proposed, restored = verified_files(candidate)
    if current.samefile(proposed) or any(original[n].samefile(restored[n]) for n in original.keys() & restored.keys()):
        raise Blocked("independent_snapshot_required")
    reference, markers = _state(current, original)
    actual, recovered = _state(proposed, restored)
    if reference != actual:
        raise Blocked("latest_auth_required")
    if markers != recovered:
        raise Blocked("revocations_mismatch")
    return {"passed": True, "files": len(markers), "markers": sum(map(len, markers.values()))}


def main(args):
    try:
        if len(args) != 2:
            raise Blocked("supply_latest_and_candidate")
        result = check(Path(args[0]), Path(args[1]))
    except Blocked as exc:
        result = {"passed": False, "reason": str(exc)}
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, RuntimeError):
        result = {"passed": False, "reason": "unverified_snapshot"}
    print(json.dumps(result, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
