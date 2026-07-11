import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class LlmProvider(str, enum.Enum):
    groq = "groq"
    gemini = "gemini"


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # BYOK (Bring Your Own Key): each user supplies their own LLM API key,
    # encrypted at rest (see app/core/crypto.py). Never a shared/global key.
    llm_provider: Mapped[LlmProvider | None] = mapped_column(
        Enum(LlmProvider, name="llm_provider_enum"), nullable=True
    )
    encrypted_api_key: Mapped[str | None] = mapped_column(Text, nullable=True)

    conversations: Mapped[list["Conversation"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
