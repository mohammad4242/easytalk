"""In-memory state for one active WebSocket conversation.

Per AGENTS.md decision: session state lives in memory only (not persisted
to DB) - one instance of this class per open WebSocket connection, held in
the local scope of the connection handler. Nothing here survives a server
restart, and nothing here is shared across connections.
"""

import uuid
from dataclasses import dataclass, field

from app.core.audio import PCM_SAMPLE_RATE, PCM_SAMPLE_WIDTH
from app.core.llm_client import ChatTurn
from app.models.conversation import Level
from app.models.user import User

# Cap conversation history sent to the LLM - bounds token cost/latency as
# the conversation grows. Not a policy limit, just a technical necessity.
MAX_HISTORY_TURNS = 16

# Cap buffered mic audio at 30s before we start dropping incoming chunks
# (backpressure - see AGENTS.md "Newly Identified Gaps").
MAX_UTTERANCE_SECONDS = 30
MAX_BUFFER_BYTES = MAX_UTTERANCE_SECONDS * PCM_SAMPLE_RATE * PCM_SAMPLE_WIDTH


@dataclass
class ConversationSession:
    user: User
    conversation_id: uuid.UUID
    level: Level
    scenario: str
    history: list[ChatTurn] = field(default_factory=list)
    audio_buffer: bytearray = field(default_factory=bytearray)
    overflow_warned: bool = False

    def append_audio(self, chunk: bytes) -> bool:
        """Returns False if the chunk was dropped due to buffer overflow."""
        if len(self.audio_buffer) + len(chunk) > MAX_BUFFER_BYTES:
            return False
        self.audio_buffer.extend(chunk)
        return True

    def take_audio(self) -> bytes:
        data = bytes(self.audio_buffer)
        self.audio_buffer.clear()
        self.overflow_warned = False
        return data

    def has_audio(self) -> bool:
        return len(self.audio_buffer) > 0

    def add_turn(self, role: str, content: str) -> None:
        self.history.append(ChatTurn(role, content))
        if len(self.history) > MAX_HISTORY_TURNS:
            self.history = self.history[-MAX_HISTORY_TURNS:]
