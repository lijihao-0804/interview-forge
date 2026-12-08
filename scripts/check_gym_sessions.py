#!/usr/bin/env python3
"""Hourly gym session watchdog for production.

Checks every account that still has a stored storage_state.  A browser is
opened only when a state file exists; users without a login state are skipped.
Results are appended to data/logs/gym/session-watch.log and summarized in
data/gym-sessions/watch-status.json.  The state file mtime is the approximate
login time, so an expired result also gives duration_since_login.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from interview_forge.core.paths import DATA_DIR
from interview_forge.services import gym, gym_session

LOG_PATH = DATA_DIR / "logs" / "gym" / "session-watch.log"
STATUS_PATH = DATA_DIR / "gym-sessions" / "watch-status.json"


def now_text() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def append_log(line: str) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    print(line, flush=True)


def read_status() -> dict:
    try:
        return json.loads(STATUS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def write_status(value: dict) -> None:
    STATUS_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATUS_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, STATUS_PATH)


def main() -> int:
    status = read_status()
    checked = 0
    try:
        conn = gym.connect()
        try:
            rows = conn.execute("SELECT username FROM gym_credentials ORDER BY username").fetchall()
        finally:
            conn.close()
    except Exception as exc:  # noqa: BLE001
        append_log(f"{now_text()} WATCH_ERROR db={type(exc).__name__}:{str(exc)[:200]}")
        return 1

    for row in rows:
        username = str(row["username"])
        state = gym_session.storage_path(username)
        if not state.exists():
            continue
        checked += 1
        checked_at = now_text()
        try:
            account = gym.credentials_status(username).get("account_masked", "")
        except Exception:  # noqa: BLE001
            account = ""
        try:
            mtime = datetime.fromtimestamp(state.stat().st_mtime, tz=timezone.utc).astimezone()
            meta = gym_session._read_json(gym_session.meta_path(username), {}) or {}
            login_text = meta.get("logged_in_at") or mtime.isoformat(timespec="seconds")
            try:
                login_at = datetime.fromisoformat(str(login_text))
                if login_at.tzinfo is None:
                    login_at = login_at.replace(tzinfo=timezone.utc)
                login_at = login_at.astimezone(timezone.utc)
            except (TypeError, ValueError):
                login_at = mtime.astimezone(timezone.utc)
            duration = max(0, int((datetime.now(timezone.utc) - login_at).total_seconds()))
            result = gym_session.check_session(username)
            valid = bool(result.get("valid"))
            item = status.get(username, {})
            item.update({
                "account_masked": account,
                "state_file": state.name,
                "logged_in_at": login_at.isoformat(timespec="seconds"),
                "last_checked_at": checked_at,
                "last_check_ok": valid,
                "last_detail": result.get("detail", ""),
                "last_url": result.get("url", ""),
                "duration_since_login_seconds": duration,
            })
            if valid:
                item["last_valid_at"] = checked_at
                item.pop("expired_at", None)
            elif item.get("last_valid_at") and not item.get("expired_at"):
                item["expired_at"] = checked_at
            status[username] = item
            append_log(
                f"{checked_at} user={username} account={account} status={'VALID' if valid else 'EXPIRED'} "
                f"logged_in_at={login_at.isoformat(timespec='seconds')} "
                f"duration_since_login_seconds={duration} detail={result.get('detail', '')}"
            )
        except Exception as exc:  # noqa: BLE001
            append_log(f"{checked_at} user={username} account={account} status=CHECK_ERROR {type(exc).__name__}:{str(exc)[:200]}")
            item = status.get(username, {})
            item.update({"account_masked": account, "last_checked_at": checked_at,
                         "last_check_ok": False, "last_detail": f"{type(exc).__name__}: {str(exc)[:200]}"})
            status[username] = item

    write_status(status)
    append_log(f"{now_text()} WATCH_DONE checked={checked}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
