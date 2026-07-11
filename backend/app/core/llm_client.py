"""Client for calling the llm-proxy service.

This is where the BYOK flow comes together: we decrypt the current user's
stored API key here and pass it to llm-proxy per-request. llm-proxy itself
never touches the database or the encryption key - it's a stateless
pass-through to Groq/Gemini.
"""

import httpx
from fastapi import HTTPException, status

from app.core.config import settings
from app.core.crypto import decrypt_api_key
from app.models.user import User


class ChatTurn:
    def __init__(self, role: str, content: str):
        self.role = role
        self.content = content


async def get_llm_reply(
    user: User,
    system_prompt: str,
    messages: list[ChatTurn],
) -> str:
    if user.llm_provider is None or user.encrypted_api_key is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "No LLM API key set. Add your Groq or Gemini API key in "
                "Settings before starting a conversation."
            ),
        )

    api_key = decrypt_api_key(user.encrypted_api_key)

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"{settings.llm_proxy_url}/chat",
            json={
                "provider": user.llm_provider.value,
                "api_key": api_key,
                "system_prompt": system_prompt,
                "messages": [{"role": m.role, "content": m.content} for m in messages],
            },
        )

    if resp.status_code == 401:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your stored LLM API key was rejected by the provider. Please update it in Settings.",
        )
    if resp.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The LLM provider returned an error. Please try again.",
        )

    return resp.json()["reply"]
