"""Symmetric encryption for user-supplied LLM API keys (BYOK).

We never store a user's Groq/Gemini key as plaintext. Fernet (from the
`cryptography` library) handles this: it's AES-128-CBC + HMAC under the
hood, with a simple encrypt(bytes) -> token / decrypt(token) -> bytes API.

The Fernet key itself lives in the ENCRYPTION_KEY env var - never in Git,
never in the DB. Anyone with DB access but not this env var cannot read
the stored keys.
"""

from cryptography.fernet import Fernet

from app.core.config import settings

_fernet = Fernet(settings.encryption_key.encode())


def encrypt_api_key(plain_api_key: str) -> str:
    return _fernet.encrypt(plain_api_key.encode("utf-8")).decode("utf-8")


def decrypt_api_key(encrypted_api_key: str) -> str:
    return _fernet.decrypt(encrypted_api_key.encode("utf-8")).decode("utf-8")
