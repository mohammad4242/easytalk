import httpx

from app.core.config import settings

DEFAULT_VOICE = "af_heart"


async def synthesize(text: str, voice: str = DEFAULT_VOICE) -> bytes:
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"{settings.tts_url}/synthesize",
            json={"text": text, "voice": voice, "speed": 1.0},
        )
    resp.raise_for_status()
    return resp.content
