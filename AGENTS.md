# AGENTS.md (Project: EasyEnglish)

## Project Overview

EasyEnglish is a web app similar to Loora: real-time voice conversation practice with an AI English tutor. Fully self-hosted STT/TTS (unlimited, free), only the LLM comes from an external API. User picks a level (basic/intermediate/advanced) and a scenario, then talks live with the AI.

## Architecture Decision Log (Why We Chose This)

- **STT**: self-hosted faster-whisper (small/medium, int8) in its own container.
  Why: real-time capable on CPU, free, unlimited, no vendor lock-in.
- **TTS**: self-hosted Kokoro (82M params) in its own container.
  Why: near-ElevenLabs quality, <2GB footprint, runs on CPU, free & unlimited.
- **LLM**: external API only (not self-hosted).
  Why: good LLMs are too large/slow to self-host on CPU with acceptable latency.
- **LLM API key model**: BYOK (Bring Your Own Key) — each user enters their own Groq or Gemini API key in Settings, encrypted (Fernet) and stored per-user in Postgres. No shared/global LLM key.
  Why: removes shared-quota/cost-control problem entirely; each user's usage is their own responsibility. Conversation start is blocked with a clear error if no key is set (no silent fallback to a shared key).
- **Frontend-backend link**: WebSocket, not plain HTTP.
  Why: conversation is real-time and bidirectional (audio chunks + live text).
- **Deployment**: Docker Compose, separate containers for fastapi, llm-proxy, stt, tts, nginx, frontend, postgres.
  Why: isolate scaling/updates per service; matches Mohammad's DevOps learning goal.
- **Auth**: custom JWT (not fastapi-users).
  Why: chosen deliberately for learning purposes — explain JWT flow step by step when implementing.
- **Audio capture**: Web Audio API + AudioWorklet (not RecordRTC).
  Why: gives raw PCM chunks needed for real-time streaming to the STT container; RecordRTC is built for full-file recording, not live streaming.
- **Session state**: in-memory on the server (not persisted to DB).
  Why: simplicity for MVP; explicitly revisit if we need multi-instance scaling later.
- **"Repeat last sentence" feature**: cache the generated TTS audio and replay it.
  Why: avoids re-calling TTS for the same text, saves compute and latency.

## Tech Stack

- **Backend**: FastAPI, async, using lifespan for startup/shutdown (load models, open DB pool, close cleanly).
- **Database**: PostgreSQL (user accounts, conversation transcripts, scenario data).
- **STT**: faster-whisper (own container), OpenAI-compatible endpoint if possible.
- **TTS**: Kokoro (own container), OpenAI-compatible endpoint if possible.
- **LLM**: external API (model TBD per conversation — use whichever the API key points to; always confirm with me before switching providers).
- **Reverse proxy**: Nginx.
- **Frontend**: React + Vite.
- **Orchestration**: Docker Compose (one service per component).

## Core Features (MVP Scope)

- Signup/login (JWT-based, built from scratch — teach the flow).
- Scenario selection: greetings/small talk, job interview, shopping, + custom free-text scenario box.
- Level selection: basic / intermediate / advanced (user picks manually, no placement test for now).
- Live conversation: user speaks -> STT streams transcript to a text box at the bottom of the screen in real time -> transcript + level + scenario build the prompt -> sent to LLM -> LLM reply -> TTS -> played to user.
- Opening line: AI greets with something like "Hi, let's talk about ___."
- Controls: Stop button, Continue conversation, ask a question about the previous AI sentence (by voice or text), click transcript text to replay that sentence's cached audio.
- Persist: user account data + full conversation transcripts in Postgres.
- Also persist user's audio (confirmed requirement — plan storage strategy, ask me about retention/size limits before implementing).

## Communication Style for This Project

- Same as global: short, title + 1-2 line explanations, bullet points.
- Every new library -> Name / Why here / Quick note format.
- Every new architecture concept -> simple English explanation, where it fits, short mental model.

## Hard Rules (Do Not)

- Do not silently swap STT/TTS/LLM providers without discussing trade-offs first.
- Do not persist session state to DB without asking first (MVP = in-memory only).
- Do not skip the design/architecture discussion when adding a new feature.
- Do not use RecordRTC or batch-only audio flows — this project is real-time by design.
- Do not add fastapi-users or similar auth libraries — auth is being built manually on purpose, for learning.
- Do not store secrets/API keys or model weights in Git.

## Resolved Decisions (Locked In)

- **LLM provider**: user-selectable per account — Groq (Llama 3.3 70B) or Gemini, via BYOK. Groq recommended to users for latency reasons, but not enforced.
  Why: BYOK model means each user's provider choice is their own; llm-proxy supports both request shapes.
- **faster-whisper model size**: small, int8.
  Why: best real-time CPU latency/accuracy trade-off for MVP; revisit after real latency testing.
- **Audio storage**: local disk volume, kept indefinitely for MVP.
  Why: simplest for MVP; revisit retention/cleanup policy once we have real usage data.
- **Dev/deploy environment**: local dev machine (8 cores / 16GB RAM) for now, cloud/VPS deployment later.
- **DB access layer**: SQLAlchemy (async) + Alembic migrations.
  Why: industry standard, best long-term learning value; auto-generates schema diffs, tracks version history.
- **DB schema (v1)**: `users` -> `conversations` -> `messages` (with `audio_path` on messages for cached TTS replay). Scenario stored as free text on `conversations` (no separate `scenarios` table — presets live as frontend constants).

## Open Questions to Resolve During Build (Ask, Do Not Assume)

(none currently — all initial open questions resolved; new ones will be added here as they come up)

## Newly Identified Gaps (Added After Review — Resolve Before Implementation)

- **Latency budget for full pipeline**: not yet formally measured end-to-end; revisit once frontend mic capture (Phase 8) allows a real browser-based timing test.
- **LLM API rate limiting / cost control**: no longer applicable in the same way — BYOK model means each user's usage is on their own API key/quota, not a shared one. No per-user cap enforced (per Resolved Decisions).

## Resolved: WebSocket Pipeline (Phase 7)

- **Backpressure handling**: audio buffer capped at 30s; further incoming audio chunks are dropped (not queued) with a one-time warning to the client until `end_utterance` is received and the buffer is cleared.
- **Error recovery**: every STT/LLM/TTS call in the WS handler is wrapped in try/except; failures send a `{"type": "error", "message": ...}` frame to the client and the connection stays alive. A top-level catch-all around message dispatch prevents any unexpected bug from killing the connection.
- **Nginx WebSocket proxy config**: done — `/ws/` location has `Upgrade`/`Connection` headers configured (see `nginx/nginx.conf`).
- **WS wire protocol** (contract for the frontend to implement in Phase 8):
  - Auth: JWT passed as `?token=` query param (browsers can't set custom WS headers).
  - Audio format: raw PCM16LE, mono, 16kHz (matches faster-whisper's native rate — no resampling needed backend-side; frontend AudioWorklet must produce this).
  - Client -> Server: `{"type":"start","level":...,"scenario":...}`, binary PCM chunks, `{"type":"end_utterance"}`, `{"type":"user_text","text":...}`, `{"type":"replay","message_id":...}`, `{"type":"stop"}`.
  - Server -> Client: `{"type":"opening"|"transcript"|"assistant_text"|"replay_audio", "text":..., "message_id":...}`, followed by a binary WAV frame for anything with audio; `{"type":"error","message":...}` for recoverable errors.
- **Network note**: Groq and Gemini both returned `403 Forbidden` when tested from this dev sandbox's network (even on unauthenticated requests) — looks like a regional/export-control block on the sandbox's network path, not a code issue. STT, error handling, and DB persistence were verified working end-to-end; the actual LLM JSON response parsing (matches documented Groq/Gemini API shapes) should be verified on Mohammad's own machine/network.

## Resolved: Frontend (Phase 8)

- **Stack**: React + Vite + react-router-dom + Tailwind CSS v4 (via `@tailwindcss/vite`).
- **Dev workflow**: `frontend/src` and `backend/app` are bind-mounted into their containers (see `docker-compose.yml`) with `--reload`/Vite HMR, so code edits don't require an image rebuild - only `npm install`-level dependency changes do.
- **Pages built**: Login, Signup, Settings (BYOK API key form), Dashboard (level + scenario picker, presets + custom text), Conversation (hold-to-talk, live transcript, text-input fallback, click-to-replay).
- **Mic capture**: `public/pcm-processor.js` is an AudioWorklet that resamples the browser's native mic rate down to 16kHz mono PCM16 in a linear-interpolation resampler, matching the WS wire-protocol contract exactly.
- **Testing note**: full browser-automated test (agent-browser, headless Chrome, no real mic) covered signup -> login -> settings -> dashboard -> conversation start -> text-message round trip -> DB/audio-cache verification. This confirmed the *entire* pipeline works end-to-end with a real Groq key at least once (`200 OK`, coherent contextual reply, cached audio file written to disk and verified on disk).
- **Network flakiness re-confirmed**: repeated the same real Groq key call several times - saw a mix of `200 OK` and `401`/`403` responses on identical requests. This is intermittent network flakiness from this sandbox (consistent with the same pattern seen earlier with Docker Hub pulls and Hugging Face downloads), not a bug in our code or a permanent block. **Not yet tested: real microphone / AudioWorklet capture in an actual browser with a real voice** - headless test environment has no mic hardware. Mohammad should test this specific part on his own machine.

## Docker Image Source Rule

- Default registry: Docker Hub.
- If Docker Hub is slow/blocked, ask before switching, or use configured mirror: <docker.arvancloud.ir>.
