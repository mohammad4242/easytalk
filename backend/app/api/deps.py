import uuid

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User

# tokenUrl is just for the OpenAPI docs "Authorize" button; the real
# validation happens in get_current_user below.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        user_id = decode_access_token(token)
    except jwt.PyJWTError:
        raise credentials_error

    try:
        user_uuid = uuid.UUID(user_id)
    except ValueError:
        raise credentials_error

    result = await db.execute(select(User).where(User.id == user_uuid))
    user = result.scalar_one_or_none()
    if user is None:
        raise credentials_error

    return user


async def get_user_from_token(token: str, db: AsyncSession) -> User | None:
    """Same validation as get_current_user, but for the WebSocket endpoint -
    browsers can't set custom headers on WS connections, so the token
    arrives as a query param instead of an Authorization header.

    Returns None instead of raising, so the caller can close the socket
    with an appropriate code rather than getting an HTTP exception.
    """
    try:
        user_id = decode_access_token(token)
        user_uuid = uuid.UUID(user_id)
    except (jwt.PyJWTError, ValueError):
        return None

    result = await db.execute(select(User).where(User.id == user_uuid))
    return result.scalar_one_or_none()
