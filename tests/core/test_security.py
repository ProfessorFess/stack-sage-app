"""Password hashing and JWT tokens."""
from datetime import UTC, datetime, timedelta

import pytest
from jose import jwt

from stack_sage.config import get_settings
from stack_sage.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from stack_sage.exceptions import AuthenticationError


def test_password_hash_roundtrip():
    h = hash_password("correct horse")
    assert h != "correct horse"
    assert verify_password("correct horse", h)
    assert not verify_password("wrong horse", h)


def test_hashes_are_salted():
    assert hash_password("same") != hash_password("same")


def test_token_roundtrip():
    assert decode_access_token(create_access_token("user-123")) == "user-123"


def test_tampered_token_is_rejected():
    token = create_access_token("user-123")
    with pytest.raises(AuthenticationError):
        decode_access_token(token[:-2] + ("AA" if token[-2:] != "AA" else "BB"))


def test_token_signed_with_other_key_is_rejected():
    s = get_settings()
    forged = jwt.encode({"sub": "admin", "exp": datetime.now(UTC) + timedelta(minutes=5)}, "not-the-key", algorithm=s.JWT_ALGORITHM)
    with pytest.raises(AuthenticationError):
        decode_access_token(forged)


def test_expired_token_is_rejected():
    s = get_settings()
    old = jwt.encode({"sub": "u", "exp": datetime.now(UTC) - timedelta(minutes=1)}, s.SECRET_KEY, algorithm=s.JWT_ALGORITHM)
    with pytest.raises(AuthenticationError):
        decode_access_token(old)


def test_token_without_subject_is_rejected():
    s = get_settings()
    t = jwt.encode({"exp": datetime.now(UTC) + timedelta(minutes=5)}, s.SECRET_KEY, algorithm=s.JWT_ALGORITHM)
    with pytest.raises(AuthenticationError):
        decode_access_token(t)
