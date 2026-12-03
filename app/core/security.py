from __future__ import annotations

import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

_password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """Хэширование пароля алгоритмом Argon2id."""
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Проверка пароля против Argon2id-хэша."""
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return False


def needs_rehash(password_hash: str) -> bool:
    """Проверка, требуется ли перехэширование при обновлении параметров Argon2."""
    return _password_hasher.check_needs_rehash(password_hash)


def generate_session_token() -> str:
    """Генерация криптостойкого токена сессии."""
    return secrets.token_urlsafe(32)
