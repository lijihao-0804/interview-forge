"""Ephemeral GitHub handles shared by the site's sibling HTTP workers only.

The launcher owns the RAM mapping. Only the random mapping name is inherited.
No socket, durable credential database, pickle or browser-side grant is added.
A slot is committed by publishing its header last under the site's file lock.
"""
from __future__ import annotations

import atexit
import hashlib
import json
import os
import re
import struct
import sys
import threading
import time
from contextlib import contextmanager
from dataclasses import asdict
from multiprocessing import shared_memory

from interview_forge.runtime import shared

_ENV = "_IF_GITHUB_RAM"
_HEADER = struct.Struct("!32sdI")
# owner, monotonic expiry and byte count. History choices contain at most
# 100 short titles, never source code, patches, summaries or file contents.
_SESSIONS = (0, 128, 128 * 1024)
_SOURCES = (128 * 128 * 1024, 512, 4096)
_SIZE = _SOURCES[0] + _SOURCES[1] * _SOURCES[2]
_mapping = None
_attach = threading.Lock()


def _service_name():
    # Direct Uvicorn under systemd also spawns siblings from one parent.
    # A different service invocation must never attach to old authorizations.
    epoch = os.environ.get("INVOCATION_ID")
    if (sys.platform == "linux" and shared.enabled() and re.fullmatch("[0-9a-f]{32}", epoch or "")
            and os.environ.get("IF_GITHUB_APP_ID")):
        name = hashlib.sha256(f"{os.getuid()}/{epoch}/{shared.root()}".encode()).hexdigest()
        return "ifgh_" + name[:32]
    return None


def active():
    return bool(os.environ.get(_ENV) or _service_name())


def _buffer():
    global _mapping
    name = os.environ.get(_ENV) or _service_name()
    if not name:
        raise ValueError
    with _attach:
        if _mapping is not None and _mapping.name != name:
            _mapping.close()
            _mapping = None
        if _mapping is None:
            try:
                region = shared_memory.SharedMemory(name=name, create=False)
            except FileNotFoundError:
                if os.environ.get(_ENV):
                    raise ValueError from None
                try:
                    region = shared_memory.SharedMemory(name=name, create=True, size=_SIZE)
                except FileExistsError:
                    region = shared_memory.SharedMemory(name=name, create=False)
            if os.name == "posix":
                meta = os.fstat(region._fd)
                if meta.st_uid != os.getuid() or meta.st_mode & 0o077:
                    region.close()
                    raise ValueError
            if region.size < _SIZE:
                region.close()
                raise ValueError
            _mapping = region
            atexit.register(_mapping.close)
            if not os.environ.get(_ENV):
                stop = threading.Event()
                threading.Thread(target=_sweep, args=(region, stop), daemon=True).start()
                atexit.register(stop.set)
        return _mapping.buf


def _slots(buf, layout, owner):
    base, count, size = layout
    now = time.monotonic()
    free, found = [], {}
    for start in range(base, base + size * count, size):
        tag, expires, n = _HEADER.unpack_from(buf, start)
        if not n:
            free.append(start)
        elif expires <= now:
            buf[start:start+size] = bytes(size)
            free.append(start)
        elif owner == tag:
            if n > size - _HEADER.size:
                raise ValueError
            pos = start + _HEADER.size
            found[start] = bytes(buf[pos:pos+n])
    return free, found


def _sweep(region, stop):
    while not stop.wait(30):
        for layout in (_SESSIONS, _SOURCES):
            try:
                with shared.mutex("github", str(layout[0])):
                    if region.buf is None:
                        return
                    _slots(region.buf, layout, None)
            except (OSError, TimeoutError):
                pass  # every operation also checks expiry


@contextmanager
def launcher(workers):
    """One Uvicorn parent, including worker replacements. Never reuse on restart."""
    global _mapping
    if workers <= 1 or not os.environ.get("IF_GITHUB_APP_ID"):
        yield
        return
    ram = shared_memory.SharedMemory(create=True, size=_SIZE)
    os.environ[_ENV] = ram.name
    stop = threading.Event()

    cleaner = threading.Thread(target=_sweep, args=(ram, stop), daemon=True)
    cleaner.start()
    try:
        yield
    finally:
        stop.set()
        cleaner.join()
        os.environ.pop(_ENV, None)
        if _mapping is not None:
            _mapping.close()
            _mapping = None
        ram.close()
        ram.unlink()


def _encode(value):
    if type(value) is bytes:
        return {"_bytes": value.hex()}
    raise TypeError


def _decode(data):
    return bytes.fromhex(data["_bytes"]) if set(data) == {"_bytes"} else data


def _restore(data, session):
    from interview_forge.ai.chat.project_context import Login
    from .github_app import _Repository, _Session
    from .github_connections import Link
    from .github_history import Pin, _Choice
    from .repository_access import _Source

    key, row = json.loads(data, object_hook=_decode)
    link = row.get("link" if session else "account")
    if link:
        link["login"] = Login(**link["login"])
        row["link" if session else "account"] = Link(**link)
    if session:
        for number, item in row["choices"].items():
            item["repo"] = _Repository(**item["repo"])
            row["choices"][number] = _Choice(**item)
        return key, _Session(**row)
    if row["pin"]:
        row["pin"]["repo"] = _Repository(**row["pin"]["repo"])
        row["pin"] = Pin(**row["pin"])
    return key, _Source(**row)


@contextmanager
def records(scope, cache, *, session=False):
    """Caller holds its process lock. Never hold either lock over network I/O."""
    if not active():
        yield
        return
    layout = _SESSIONS if session else _SOURCES
    owner = hashlib.sha256(scope.encode()).digest()
    size = layout[2]
    with shared.mutex("github", str(layout[0])):
        buf = _buffer()
        free, saved = _slots(buf, layout, owner)
        if cache:
            raise ValueError
        try:
            cache.update(_restore(data, session) for data in saved.values())
            try:
                yield
            finally:
                # Also persist revocations and one-shot OAuth consumption on errors.
                records_to_save = list(cache.items())
                encoded = [json.dumps([k, asdict(v)], default=_encode, ensure_ascii=False,
                                      separators=(",", ":")).encode() for k, v in records_to_save]
                if len(encoded) > len(saved) + len(free) or any(len(v) > size - _HEADER.size for v in encoded):
                    raise ValueError("项目临时空间繁忙，请稍后再试。")
                for i, start in enumerate([*saved, *free[:max(0, len(encoded)-len(saved))]]):
                    if i < len(encoded) and saved.get(start) == encoded[i]:
                        continue
                    buf[start:start+size] = bytes(size)
                    if i < len(encoded):
                        pos = start + _HEADER.size
                        buf[pos:pos+len(encoded[i])] = encoded[i]
                        _HEADER.pack_into(buf, start, owner, records_to_save[i][1].expires, len(encoded[i]))
        finally:
            cache.clear()
