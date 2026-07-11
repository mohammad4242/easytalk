import io
import os
from contextlib import asynccontextmanager
from pathlib import Path

import requests
import soundfile as sf
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from kokoro_onnx import Kokoro
from pydantic import BaseModel

MODEL_DIR = Path("/data/models")
MODEL_PATH = MODEL_DIR / "kokoro-v1.0.fp16.onnx"
VOICES_PATH = MODEL_DIR / "voices-v1.0.bin"

MODEL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.fp16.onnx"
VOICES_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin"

DEFAULT_VOICE = "af_heart"

kokoro: Kokoro | None = None


def _download(url: str, dest: Path) -> None:
    if dest.exists():
        print(f"tts: {dest.name} already cached, skipping download")
        return

    print(f"tts: downloading {dest.name}...")
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest.with_suffix(dest.suffix + ".part")

    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        downloaded = 0
        total = int(r.headers.get("content-length", 0))
        with open(tmp_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=8 * 1024 * 1024):
                f.write(chunk)
                downloaded += len(chunk)
                if total:
                    print(f"tts: {dest.name} {downloaded / total:.0%}", end="\r")
    tmp_path.rename(dest)
    print(f"\ntts: {dest.name} download complete")


@asynccontextmanager
async def lifespan(app: FastAPI):
    global kokoro
    _download(MODEL_URL, MODEL_PATH)
    _download(VOICES_URL, VOICES_PATH)

    print("tts: loading kokoro model...")
    kokoro = Kokoro(str(MODEL_PATH), str(VOICES_PATH))
    print("tts: model loaded, ready")
    yield
    print("tts: shutting down")


app = FastAPI(title="EasyEnglish TTS Service", lifespan=lifespan)


class SynthesizeRequest(BaseModel):
    text: str
    voice: str = DEFAULT_VOICE
    speed: float = 1.0


@app.get("/health")
async def health():
    return {"status": "ok", "service": "tts", "model_loaded": kokoro is not None}


@app.post("/synthesize")
async def synthesize(payload: SynthesizeRequest):
    samples, sample_rate = kokoro.create(
        payload.text, voice=payload.voice, speed=payload.speed, lang="en-us"
    )

    buffer = io.BytesIO()
    sf.write(buffer, samples, sample_rate, format="WAV")
    buffer.seek(0)

    return StreamingResponse(buffer, media_type="audio/wav")
