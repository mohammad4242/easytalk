"""Audio format helpers.

Wire-protocol contract with the frontend (documented here since it's the
source of truth): incoming mic audio is raw PCM, 16-bit signed little-endian,
mono, 16kHz - this matches faster-whisper's native input rate, so no
resampling is needed on the backend.
"""

import io
import wave
from pathlib import Path

PCM_SAMPLE_RATE = 16000
PCM_SAMPLE_WIDTH = 2  # bytes (16-bit)
PCM_CHANNELS = 1

AUDIO_DIR = Path("/data/audio")


def pcm_to_wav_bytes(pcm_bytes: bytes) -> bytes:
    """Wrap raw PCM16 mono bytes in a WAV container (in-memory, no temp file)."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wf:
        wf.setnchannels(PCM_CHANNELS)
        wf.setsampwidth(PCM_SAMPLE_WIDTH)
        wf.setframerate(PCM_SAMPLE_RATE)
        wf.writeframes(pcm_bytes)
    return buffer.getvalue()


def save_audio_file(conversation_id: str, message_id: str, wav_bytes: bytes) -> str:
    """Save generated TTS audio to disk for later replay. Returns the path
    stored on the message row."""
    conv_dir = AUDIO_DIR / str(conversation_id)
    conv_dir.mkdir(parents=True, exist_ok=True)

    path = conv_dir / f"{message_id}.wav"
    path.write_bytes(wav_bytes)
    return str(path)


def load_audio_file(path: str) -> bytes:
    return Path(path).read_bytes()
