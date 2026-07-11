import tempfile
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, UploadFile
from faster_whisper import WhisperModel

# Loaded once at startup, reused for every request - loading a whisper
# model takes several seconds, far too slow to do per-request.
model: WhisperModel | None = None

MODEL_SIZE = "small"
COMPUTE_TYPE = "int8"  # best real-time CPU latency/accuracy trade-off (see AGENTS.md)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global model
    print(f"stt: loading faster-whisper model '{MODEL_SIZE}' ({COMPUTE_TYPE})...")
    model = WhisperModel(MODEL_SIZE, device="cpu", compute_type=COMPUTE_TYPE)
    print("stt: model loaded, ready")
    yield
    print("stt: shutting down")


app = FastAPI(title="EasyEnglish STT Service", lifespan=lifespan)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "stt", "model_loaded": model is not None}


@app.post("/transcribe")
async def transcribe(file: UploadFile = File(...)):
    # faster-whisper reads from a file path (or file-like object); a temp
    # file is the simplest reliable way to hand it arbitrary upload data.
    with tempfile.NamedTemporaryFile(suffix=".wav") as tmp:
        contents = await file.read()
        tmp.write(contents)
        tmp.flush()

        segments, info = model.transcribe(tmp.name, language="en", beam_size=5)
        text = "".join(segment.text for segment in segments)

    return {
        "text": text.strip(),
        "language": info.language,
        "language_probability": info.language_probability,
    }
