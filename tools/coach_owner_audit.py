"""Compare two verified offline IF backups. No writes on the command line."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path


def offline(path):
    return closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True))


def verified_files(folder):
    files = {}
    auth = None
    for record in json.loads((folder / "db-manifest.json").read_text(encoding="utf8")):
        if record["category"] != "user DB" and Path(record.get("source") or record["backup"]).name != "auth.db":
            continue
        backup = (folder / record["backup"]).resolve()
        if not backup.is_relative_to(folder.resolve()) or not backup.is_file():
            raise ValueError("invalid backup path")
        with backup.open("rb") as stream:
            checksum = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1 << 20), b""):
                checksum.update(chunk)
        if checksum.hexdigest() != record["sha256"]:
            raise ValueError("checksum mismatch")
        source = Path(record.get("source") or record["backup"])
        if source.name == "auth.db":
            if auth:
                raise ValueError("duplicate authentication database")
            auth = backup
        if record["category"] == "user DB" and source.name == "hot100-study.db" and source.parent.parent.name == "users":
            if source.parent.name in files:
                raise ValueError("duplicate learning database")
            files[source.parent.name] = backup
    if not auth or not files:
        raise ValueError("missing databases")
    return auth, files


def index(folder):
    auth, files = verified_files(folder)
    with offline(auth) as db:
        accounts = {name: (uid, created) for uid, name, created in
                    db.execute("SELECT id, username, created_at FROM users")}
        coaches = dict(db.execute("SELECT session_id, user_id FROM coach_conversations"))
    return accounts, files, coaches


def digest(db):
    # SQLite backups may change header counters and the schema cookie.
    data = db.serialize()
    return hashlib.sha256(data[:24] + data[28:40] + data[44:92] + data[96:]).digest()


def sessions(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='chat_sessions'").fetchone():
        return set()
    return {r[0] for r in db.execute("SELECT id FROM chat_sessions WHERE length(id)>=24")}


def compare(current, previous, *, candidates=None):
    accounts, files, coaches = index(current)
    old_accounts, old_files, _ = index(previous)
    counts = Counter(accounts=len(accounts), files=len(files), previous_files=len(old_files),
                     no_file=len(accounts.keys() - files.keys()), orphan=len(files.keys() - accounts.keys()))
    for name in sorted(accounts.keys() & files.keys()):
        uid = accounts[name][0]
        with offline(files[name]) as db:
            ids = sessions(db)
            known = {coaches[key] for key in ids if key in coaches}
            if known == {uid}:
                counts["coach_bound"] += 1
                if candidates is not None:
                    candidates[name] = (*accounts[name], digest(db).hex())
            elif known:
                counts["conflict"] += 1
            elif old_accounts.get(name) != accounts[name] or name not in old_files:
                counts["no_prior_match"] += 1
            else:
                with offline(old_files[name]) as old:
                    if digest(db) == digest(old):
                        counts["same_prior_snapshot"] += 1
                        if candidates is not None:
                            candidates[name] = (*accounts[name], digest(db).hex())
                    elif ids & sessions(old):
                        counts["same_prior_session"] += 1
                    else:
                        counts["changed_without_evidence"] += 1
    return dict(counts)


def stage_verified(current, previous, *, record=False):
    """Run with the IF runtime configured and writers stopped. Only touch auth.

    This is a one-time cutover operation, not a repair path. Never re-admit
    a missing marker, change an admitted fingerprint or guess from a filename.
    """
    from interview_forge.services.auth import LEARNING_OWNER_SCHEMA, user_db_path
    from interview_forge.core.runtime import server_runtime
    from interview_forge.services.learning_owner import OwnershipConflict, snapshot_digest

    if current.samefile(previous):
        raise OwnershipConflict()
    candidates = {}
    counts = compare(current, previous, candidates=candidates)
    if counts["orphan"] or len(candidates) != counts["accounts"]:
        raise OwnershipConflict()
    auth_path = Path(server_runtime.AUTH_DB_PATH)
    if auth_path.resolve() != auth_path.absolute() or not auth_path.is_file():
        raise OwnershipConflict()
    uri = auth_path.absolute().as_uri() + ("?mode=rw" if record else "?mode=ro")
    with closing(sqlite3.connect(uri, uri=True, isolation_level=None)) as auth, auth:
        auth.execute("PRAGMA foreign_keys=ON")
        auth.execute("BEGIN IMMEDIATE" if record else "BEGIN")
        if record:
            for statement in LEARNING_OWNER_SCHEMA.strip().rstrip(";").split(";"):
                auth.execute(statement)
        tables = {row[0] for row in auth.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        users = {name:(uid,created) for uid,name,created in auth.execute("SELECT id,username,created_at FROM users")}
        if users != {name: row[:2] for name,row in candidates.items()}:
            raise OwnershipConflict()
        for name, (uid, _, expected) in candidates.items():
            path = user_db_path(name)
            if not path.is_file() or ("learning_db_owners" in tables and auth.execute(
                "SELECT 1 FROM learning_db_owners WHERE user_id=?", (uid,)
            ).fetchone()):
                raise OwnershipConflict()
            with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as source:
                source.execute("BEGIN")
                if source.execute("SELECT 1 FROM sqlite_master WHERE name='if_learning_owner'").fetchone():
                    raise OwnershipConflict()
                if snapshot_digest(source) != expected:
                    raise OwnershipConflict()
            old = (auth.execute("SELECT snapshot FROM learning_db_admissions WHERE user_id=?", (uid,)).fetchone()
                   if "learning_db_admissions" in tables else None)
            if old and old[0] != expected:
                raise OwnershipConflict()
            if record and not old:
                auth.execute("INSERT INTO learning_db_admissions VALUES(?,?)", (uid, expected))
    return counts


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("supply current and previous verified backup directories")
    try:
        print(json.dumps(compare(Path(sys.argv[1]), Path(sys.argv[2])), sort_keys=True))
    except Exception as exc:
        raise SystemExit("Offline comparison stopped (" + type(exc).__name__ + ")") from None
