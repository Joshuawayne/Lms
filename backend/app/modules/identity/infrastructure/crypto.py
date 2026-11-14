"""Fernet token encryption adapter for provider tokens retained server-side.

Provider access and refresh tokens are encrypted before persistence in
lms.application_sessions so database snapshots or read queries never expose
usable bearer or refresh credentials in plaintext.
"""

from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken
from pydantic import SecretStr

from app.modules.identity.application.errors import UnauthenticatedError
from app.modules.identity.application.ports import TokenCipherPort


class FernetTokenCipher(TokenCipherPort):
    """Symmetric authenticated encryption using cryptography.fernet.Fernet."""

    def __init__(self, key: SecretStr) -> None:
        self._fernet = Fernet(key.get_secret_value().strip().encode("ascii"))

    def encrypt(self, plaintext: str) -> bytes:
        if not plaintext:
            raise ValueError("Cannot encrypt an empty provider token")
        return self._fernet.encrypt(plaintext.encode("utf-8"))

    def decrypt(self, ciphertext: bytes) -> str:
        try:
            return self._fernet.decrypt(bytes(ciphertext)).decode("utf-8")
        except (InvalidToken, ValueError, TypeError) as err:
            raise UnauthenticatedError(
                "Session credentials could not be verified. Please sign in again."
            ) from err
