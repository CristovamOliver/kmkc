import hashlib
import secrets
import threading
import time
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.core.config import get_settings

_password_hasher = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
)


def hash_password(plain_password: str) -> str:
    """Hash a plain-text password using Argon2id."""
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plain-text password against an Argon2id hash."""
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except VerifyMismatchError:
        return False


_DUMMY_PASSWORD_HASH = _password_hasher.hash("kmkc-constant-time-dummy-password")


def verify_dummy_password(plain_password: str) -> None:
    """Run Argon2id verification against a dummy hash to mitigate email timing enumeration."""
    verify_password(plain_password, _DUMMY_PASSWORD_HASH)


def generate_opaque_token(num_bytes: int = 48) -> str:
    """Generate a URL-safe cryptographically random token."""
    return secrets.token_urlsafe(num_bytes)


def hash_token(raw_token: str) -> str:
    """Compute a deterministic SHA-256 hex digest for storing opaque tokens safely."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


class AccessTokenRevocationStore:
    """In-memory revocation store for immediate JWT access token invalidation."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._revoked_jtis: dict[str, float] = {}
        self._user_revoked_before_ns: dict[str, tuple[int, float]] = {}

    def _prune(self, now_ts: float) -> None:
        expired_jtis = [jti for jti, exp in self._revoked_jtis.items() if exp <= now_ts]
        for jti in expired_jtis:
            self._revoked_jtis.pop(jti, None)

        expired_users = [
            uid for uid, (_, expires_at) in self._user_revoked_before_ns.items() if expires_at <= now_ts
        ]
        for uid in expired_users:
            self._user_revoked_before_ns.pop(uid, None)

    def revoke_jti(self, jti: str, exp_timestamp: float) -> None:
        now_ts = time.time()
        with self._lock:
            self._prune(now_ts)
            if exp_timestamp > now_ts:
                self._revoked_jtis[jti] = float(exp_timestamp)

    def revoke_user(self, user_id: UUID) -> None:
        settings = get_settings()
        now_ts = time.time()
        cutoff_ns = time.time_ns()
        ttl_seconds = max(60, settings.access_token_expire_minutes * 60 + 60)
        with self._lock:
            self._prune(now_ts)
            self._user_revoked_before_ns[str(user_id)] = (cutoff_ns, now_ts + ttl_seconds)

    def is_revoked(self, jti: str, user_id: UUID, issued_ns: int | None) -> bool:
        now_ts = time.time()
        with self._lock:
            exp = self._revoked_jtis.get(jti)
            if exp is not None:
                if exp > now_ts:
                    return True
                self._revoked_jtis.pop(jti, None)

            user_entry = self._user_revoked_before_ns.get(str(user_id))
            if user_entry is not None:
                cutoff_ns, expires_at = user_entry
                if expires_at <= now_ts:
                    self._user_revoked_before_ns.pop(str(user_id), None)
                    return False
                if issued_ns is None or issued_ns <= cutoff_ns:
                    return True
        return False

    def reset(self) -> None:
        with self._lock:
            self._revoked_jtis.clear()
            self._user_revoked_before_ns.clear()


_revocation_store = AccessTokenRevocationStore()


def revoke_access_token_jti(jti: str, exp_timestamp: float) -> None:
    """Immediately revoke a single JWT access token by its jti until expiration."""
    _revocation_store.revoke_jti(jti, exp_timestamp)


def revoke_user_access_tokens(user_id: UUID) -> None:
    """Immediately invalidate all previously issued access tokens for a user."""
    _revocation_store.revoke_user(user_id)


def is_access_token_revoked(jti: str, user_id: UUID, issued_ns: int | None) -> bool:
    """Check whether an access token has been revoked individually or by user cutoff."""
    return _revocation_store.is_revoked(jti, user_id, issued_ns)


def reset_revoked_tokens() -> None:
    """Clear in-memory revoked access tokens (for test isolation)."""
    _revocation_store.reset()


def create_access_token(
    subject: UUID,
    role: str,
    expires_delta: timedelta | None = None,
) -> tuple[str, int]:
    """Create a signed JWT access token with minimal claims and return (token, expires_in_seconds)."""
    settings = get_settings()
    delta = expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    now = datetime.now(UTC)
    expire = now + delta
    payload: dict[str, Any] = {
        "sub": str(subject),
        "role": role,
        "type": "access",
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "jti": str(uuid4()),
        "iat": int(now.timestamp()),
        "ts_ns": time.time_ns(),
        "exp": int(expire.timestamp()),
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    return token, int(delta.total_seconds())


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and strictly validate a JWT access token (algorithm, iss, aud, type, required claims)."""
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        options={"require": ["sub", "exp", "iat", "jti", "iss", "aud", "type"]},
    )
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type")
    return payload
