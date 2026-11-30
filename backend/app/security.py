from __future__ import annotations

import hashlib
import hmac
import secrets
import time

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.config import settings

SESSION_COOKIE = "fs_session"
CSRF_COOKIE = "fs_csrf"
CSRF_HEADER = "X-CSRF-Token"

_PBKDF2_ITERATIONS = 260_000
_serializer = URLSafeTimedSerializer(settings.secret_key, salt="flower-shop-session")


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt_hex, digest_hex = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            int(iterations),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest.hex(), digest_hex)


def create_session_token(user_id: int) -> str:
    return _serializer.dumps({"uid": user_id})


def read_session_token(token: str) -> int | None:
    try:
        data = _serializer.loads(token, max_age=settings.session_max_age)
    except (BadSignature, SignatureExpired):
        return None
    user_id = data.get("uid")
    return user_id if isinstance(user_id, int) else None


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def csrf_tokens_match(cookie_value: str | None, header_value: str | None) -> bool:
    if not cookie_value or not header_value:
        return False
    return hmac.compare_digest(cookie_value, header_value)


class LoginLimiter:
    def __init__(self, max_attempts: int = 5, window_seconds: int = 15 * 60) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._attempts: dict[tuple[str, str], list[float]] = {}

    def _key(self, ip: str, email: str) -> tuple[str, str]:
        return ip, email.strip().lower()

    def is_blocked(self, ip: str, email: str) -> bool:
        key = self._key(ip, email)
        now = time.monotonic()
        attempts = [moment for moment in self._attempts.get(key, []) if now - moment < self.window_seconds]
        self._attempts[key] = attempts
        return len(attempts) >= self.max_attempts

    def register_failure(self, ip: str, email: str) -> None:
        key = self._key(ip, email)
        self._attempts.setdefault(key, []).append(time.monotonic())

    def reset(self, ip: str, email: str) -> None:
        self._attempts.pop(self._key(ip, email), None)


login_limiter = LoginLimiter()
