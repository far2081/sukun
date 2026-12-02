"""Pydantic schemas for support session endpoints."""

from pydantic import BaseModel, Field


class CreateSessionRequest(BaseModel):
    """Request to start a new emotional support session."""

    language: str = Field(default="en", min_length=2, max_length=16)
    tone: str = Field(default="warm", min_length=2, max_length=32)
    notes: str = Field(default="", max_length=500)


class SessionResponse(BaseModel):
    """Safe support session status and metadata."""

    session_id: str
    status: str
    active: bool
    language: str
    tone: str
    journey_phase: str
    duration_seconds: int
    trial_limit_seconds: int
    trial_remaining_seconds: int
    trial_exhausted: bool
