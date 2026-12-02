"""Pydantic schemas for conversation endpoints."""

from datetime import datetime

from pydantic import BaseModel, Field


class SendMessageRequest(BaseModel):
    """User message payload."""

    message: str = Field(min_length=1, max_length=4000)
    language: str | None = Field(default=None, max_length=16)


class SendMessageResponse(BaseModel):
    """Consistent, safe assistant response payload (no internal prompts or keys)."""

    status: str
    session_id: str
    response: str
    language: str
    journey_phase: str
    response_mode: str
    safety_category: str
    safety_override: bool
    trial_remaining_seconds: int


class ConversationMessageItem(BaseModel):
    """Persisted conversation message view."""

    id: str
    role: str
    content: str
    language: str
    safety_category: str
    created_at: datetime


class ConversationHistoryResponse(BaseModel):
    """List of messages for an owned session."""

    session_id: str
    messages: list[ConversationMessageItem]


class VoiceTurnResponse(SendMessageResponse):
    """Voice-to-voice turn response (STT -> ConversationService -> TTS)."""

    transcript: str
    voice_mode: str = "turn_based_stt_tts"
