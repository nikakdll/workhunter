from app.core.security import hash_password, verify_password


def test_password_hash_roundtrip_short() -> None:
    h = hash_password("secret123")
    assert verify_password("secret123", h)
    assert not verify_password("wrong", h)


def test_password_hash_roundtrip_long_over_72_bytes() -> None:
    plain = "пароль-" * 30  # >72 bytes in UTF-8
    h = hash_password(plain)
    assert verify_password(plain, h)
    assert not verify_password(plain + "x", h)


def test_verify_empty_hash() -> None:
    assert verify_password("x", "") is False
