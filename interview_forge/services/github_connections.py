"""Opt-in server-only GitHub App grants. No background repository access."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import time
from contextlib import closing
from dataclasses import dataclass

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from interview_forge.services.auth import connect_auth

_GONE = "GitHub 关联已失效，请重新连接。"


def _key_bytes():
    try:
        key = base64.b64decode(os.getenv("IF_GITHUB_GRANT_KEY", ""), altchars=b"-_", validate=True)
        if len(key) != 32:
            raise ValueError
        return key
    except (ValueError, TypeError, UnicodeError):
        raise ValueError(_GONE) from None


def enabled():
    try:
        _key_bytes()
        return True
    except ValueError:
        return False


@dataclass(frozen=True, repr=False)
class Link:
    login: object
    generation: str
    binding: bytes
    key_id: bytes

    @property
    def ident(self):
        return self.login.owner, self.generation

    def _aad(self):
        return f"if-github/v1/{self.login.owner}/{self.generation}/".encode() + self.binding

    def _key(self):
        key = _key_bytes()
        if hashlib.sha256(key).digest() != self.key_id:
            raise ValueError(_GONE)
        return key

    def check(self, gate=None):
        if gate is None:
            with closing(connect_auth()) as db:
                self.check(db)
            return
        self.login.check(gate)
        self._key()
        if not gate.execute(
            "SELECT 1 FROM github_connections WHERE user_id=? AND generation=? AND sealed IS NOT NULL AND rotating IS NULL",
            self.ident,
        ).fetchone():
            raise ValueError(_GONE)

    def forget(self):
        with closing(connect_auth()) as db:
            db.execute("DELETE FROM github_connections WHERE user_id=? AND generation=?", self.ident)

    def _pair(self, db):
        data = db.execute(
            "SELECT sealed FROM github_connections WHERE user_id=? AND generation=?", self.ident
        ).fetchone()[0]
        try:
            return json.loads(AESGCM(self._key()).decrypt(data[:12], data[12:], self._aad()))
        except (InvalidTag, TypeError, ValueError):
            raise ValueError(_GONE) from None

    def rejected(self, access):
        # A delayed 401 for the previous token must not tear down a newer pair.
        with closing(connect_auth()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            self.check(db)
            if secrets.compare_digest(self._pair(db)["access"], access):
                db.execute("DELETE FROM github_connections WHERE user_id=? AND generation=?", self.ident)

    def save(self, pair, rotating=None):
        nonce = secrets.token_bytes(12)
        sealed = nonce + AESGCM(self._key()).encrypt(nonce, json.dumps(pair).encode(), self._aad())
        with closing(connect_auth()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            self.login.check(db)
            if not db.execute(
                """UPDATE github_connections SET sealed=?, rotating=NULL
                   WHERE user_id=? AND generation=? AND rotating IS ?
                   AND (sealed IS NULL OR rotating IS NOT NULL)""",
                (sealed, *self.ident, rotating),
            ).rowcount:
                raise ValueError(_GONE)

    def load(self, renew):
        # A refresh token is single use. Claim it before any network IO, and
        # never retry a possibly consumed token, even after a worker crash.
        with closing(connect_auth()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            self.check(db)
            pair = self._pair(db)
            if pair["until"] > time.time() + 90:
                return pair
            claim = secrets.token_hex(16)
            db.execute("UPDATE github_connections SET rotating=? WHERE user_id=? AND generation=?", (claim, *self.ident))
        try:
            if pair["renew_until"] <= time.time() + 30:
                raise ValueError(_GONE)
            updated = renew(pair)
            self.save(updated, claim)
            return updated
        except Exception:
            self.forget()
            raise


def start(login, binding):
    link = Link(login, secrets.token_hex(24), binding, hashlib.sha256(_key_bytes()).digest())
    with closing(connect_auth()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        login.check(db)
        db.execute(
            """INSERT INTO github_connections(user_id,generation) VALUES(?,?)
               ON CONFLICT(user_id) DO UPDATE SET generation=excluded.generation, sealed=NULL, rotating=NULL""",
            link.ident,
        )
    return link


def find(login, binding):
    if not enabled():
        return None
    with closing(connect_auth()) as db:
        login.check(db)
        row = db.execute(
            "SELECT generation FROM github_connections WHERE user_id=? AND sealed IS NOT NULL AND rotating IS NULL",
            (login.owner,),
        ).fetchone()
    return Link(login, row[0], binding, hashlib.sha256(_key_bytes()).digest()) if row else None


def disconnect(login):
    with closing(connect_auth()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        login.check(db)
        db.execute("DELETE FROM github_connections WHERE user_id=?", (login.owner,))
