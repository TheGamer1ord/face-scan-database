"""Admin password hashing. No pages and no image processing."""

from __future__ import annotations

import hashlib
import hmac
import os


def hash_password(password: str, salt: bytes | None = None) -> str:
    if salt is None:
        salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
    return salt.hex() + ":" + digest.hex()


def verify_password(password: str, stored: str) -> bool:
    salt_hex, _digest = stored.split(":", 1)
    check = hash_password(password, bytes.fromhex(salt_hex))
    return hmac.compare_digest(check, stored)
