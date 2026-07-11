from enum import Enum

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="EasyEnglish LLM Proxy")

GROQ_DEFAULT_MODEL = "llama-3.3-70b-versatile"
GEMINI_DEFAULT_MODEL = "gemini-2.0-flash"

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
GEMINI_GENERATE_URL_TEMPLATE = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
)


class Provider(str, Enum):
    groq = "groq"
    gemini = "gemini"


class ChatMessage(BaseModel):
    role: str  # "user" or "assistant"
    content: str


class ChatRequest(BaseModel):
    # This is a stateless proxy (BYOK model): the caller (fastapi) decrypts
    # the user's own key and passes it in per-request. Never persisted here.
    provider: Provider
    api_key: str
    system_prompt: str
    messages: list[ChatMessage]
    model: str | None = None


class ChatResponse(BaseModel):
    reply: str


@app.get("/health")
async def health():
    return {"status": "ok", "service": "llm-proxy"}


async def _call_groq(payload: ChatRequest) -> str:
    model = payload.model or GROQ_DEFAULT_MODEL
    messages = [{"role": "system", "content": payload.system_prompt}]
    messages += [{"role": m.role, "content": m.content} for m in payload.messages]

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            GROQ_CHAT_URL,
            headers={"Authorization": f"Bearer {payload.api_key}"},
            json={"model": model, "messages": messages},
        )

    if resp.status_code in (401, 403):
        raise HTTPException(status_code=401, detail="Invalid Groq API key")
    resp.raise_for_status()

    data = resp.json()
    return data["choices"][0]["message"]["content"]


async def _call_gemini(payload: ChatRequest) -> str:
    model = payload.model or GEMINI_DEFAULT_MODEL
    url = GEMINI_GENERATE_URL_TEMPLATE.format(model=model)

    # Gemini has no "assistant" role - it uses "model" instead.
    contents = [
        {"role": "model" if m.role == "assistant" else "user", "parts": [{"text": m.content}]}
        for m in payload.messages
    ]

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            url,
            params={"key": payload.api_key},
            json={
                "systemInstruction": {"parts": [{"text": payload.system_prompt}]},
                "contents": contents,
            },
        )

    if resp.status_code in (400, 401, 403):
        raise HTTPException(status_code=401, detail="Invalid Gemini API key")
    resp.raise_for_status()

    data = resp.json()
    return data["candidates"][0]["content"]["parts"][0]["text"]


@app.post("/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest):
    if payload.provider == Provider.groq:
        reply = await _call_groq(payload)
    else:
        reply = await _call_gemini(payload)

    return ChatResponse(reply=reply)
