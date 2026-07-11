"""Password hashing and JWT helpers.

Kept deliberately simple and explicit (no fastapi-users) so the auth flow
is easy to read end-to-end: hash/verify passwords, issue/verify tokens.
"""

from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.core.config import settings

JWT_ALGORITHM = "HS256"


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password. bcrypt generates its own random salt."""
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))


def create_access_token(user_id: str) -> str:
    """Create a JWT that expires after settings.jwt_expire_minutes.

    'sub' (subject) is the standard JWT claim for "who this token is about".
    """
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    payload = {"sub": user_id, "exp": expire}
    return jwt.encode(payload, settings.jwt_secret, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> str:
    """Decode a JWT and return the user_id (sub claim).

    Raises jwt.PyJWTError (or subclasses like ExpiredSignatureError) on
    invalid/expired tokens - the caller is expected to catch these.
    """
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[JWT_ALGORITHM])
    return payload["sub"]
