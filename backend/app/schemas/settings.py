from pydantic import BaseModel, Field

from app.models.user import LlmProvider


class ApiKeyRequest(BaseModel):
    provider: LlmProvider
    api_key: str = Field(min_length=1, max_length=512)


class ApiKeyStatusResponse(BaseModel):
    """Never return the actual key - only whether one is set and for which provider."""

    provider: LlmProvider | None
    has_key: bool
