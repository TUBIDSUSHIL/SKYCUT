"""Email + password accounts with a signed session cookie."""
from __future__ import annotations

import hashlib
import hmac
import os
from typing import Optional

from fastapi import Cookie, HTTPException
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.config import settings
from app.db import User, session

COOKIE = "sc_session"
MAX_AGE = 60 * 60 * 24 * 14
_signer = URLSafeTimedSerializer(settings.secret_key, salt="session")


def hash_pw(pw: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1)
    return salt.hex() + ":" + dk.hex()


def check_pw(pw: str, stored: str) -> bool:
    salt_hex, dk_hex = stored.split(":")
    dk = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt_hex), n=2**14, r=8, p=1)
    return hmac.compare_digest(dk.hex(), dk_hex)


def make_token(user_id: str) -> str:
    return _signer.dumps(user_id)


def current_user(sc_session: Optional[str] = Cookie(default=None)) -> User:
    if not sc_session:
        raise HTTPException(401, "Sign in first")
    try:
        uid = _signer.loads(sc_session, max_age=MAX_AGE)
    except BadSignature:
        raise HTTPException(401, "Session expired")
    with session() as s:
        user = s.get(User, uid)
    if not user:
        raise HTTPException(401, "Unknown user")
    return user
