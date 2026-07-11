from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.crypto import encrypt_api_key
from app.db.session import get_db
from app.models.user import User
from app.schemas.settings import ApiKeyRequest, ApiKeyStatusResponse

router = APIRouter(prefix="/settings", tags=["settings"])


@router.put("/api-key", response_model=ApiKeyStatusResponse, status_code=status.HTTP_200_OK)
async def set_api_key(
    payload: ApiKeyRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    current_user.llm_provider = payload.provider
    current_user.encrypted_api_key = encrypt_api_key(payload.api_key)
    await db.commit()

    return ApiKeyStatusResponse(provider=current_user.llm_provider, has_key=True)


@router.get("/api-key", response_model=ApiKeyStatusResponse)
async def get_api_key_status(current_user: User = Depends(get_current_user)):
    return ApiKeyStatusResponse(
        provider=current_user.llm_provider,
        has_key=current_user.encrypted_api_key is not None,
    )


@router.delete("/api-key", response_model=ApiKeyStatusResponse)
async def delete_api_key(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    current_user.llm_provider = None
    current_user.encrypted_api_key = None
    await db.commit()

    return ApiKeyStatusResponse(provider=None, has_key=False)
