import httpx

from app.core.config import settings


async def transcribe(wav_bytes: bytes) -> str:
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"{settings.stt_url}/transcribe",
            files={"file": ("audio.wav", wav_bytes, "audio/wav")},
        )
    resp.raise_for_status()
    return resp.json()["text"]
