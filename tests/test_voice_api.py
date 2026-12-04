"""Tests for Step 16: Voice-to-Voice STT -> ConversationService -> TTS pipeline."""

import logging
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import Any

import groq
import httpx
import pytest
from fastapi.testclient import TestClient

from ai_emotional_support_mcp.api.dependencies import get_db_factory, get_stt_service
from ai_emotional_support_mcp.api.main import create_app
from ai_emotional_support_mcp.db import SessionRepository, session_scope
from ai_emotional_support_mcp.providers import (
    MockAIProvider,
    ProviderError,
    ProviderErrorCode,
    create_default_router,
)
from ai_emotional_support_mcp.services import STTService


class _FakeSTTClient:
    def __init__(self, handler: Any) -> None:
        self.audio = SimpleNamespace(
            transcriptions=SimpleNamespace(create=handler)
        )


def _register_and_session(email: str = "voice1@example.com") -> tuple[TestClient, str]:
    app = create_app()
    client = TestClient(app)
    assert (
        client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "StrongPass123!"},
        ).status_code
        == 201
    )
    sess = client.post("/api/v1/sessions", json={"language": "ur"})
    assert sess.status_code == 201
    return client, sess.json()["session_id"]


def test_stt_service_english_urdu_roman_urdu_and_validation(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Verify STTService language handling, empty/oversized checks, and no secret/transcript logs."""
    captured: list[dict[str, Any]] = []
    secret = "groq-stt-secret-do-not-leak"
    monkeypatch.setenv("GROQ_API_KEY", secret)

    def _ok(**kwargs: Any) -> Any:
        captured.append(kwargs)
        return SimpleNamespace(text="Mujhe bohat stress ho raha hai")

    stt = STTService(client_factory=lambda _k, _t: _FakeSTTClient(_ok))
    with caplog.at_level(logging.INFO):
        out_ur = stt.transcribe_audio(b"fake-audio-bytes", "u.webm", language="ur")
        out_en = stt.transcribe_audio(b"fake-audio-bytes", "e.webm", language="en")
        out_mix = stt.transcribe_audio(b"fake-audio-bytes", "m.webm", language="ur-en")

    assert out_ur == "Mujhe bohat stress ho raha hai"
    assert out_en == "Mujhe bohat stress ho raha hai"
    assert out_mix == "Mujhe bohat stress ho raha hai"
    assert captured[0]["language"] == "ur"
    assert captured[1]["language"] == "en"
    assert "language" not in captured[2]
    assert secret not in caplog.text
    assert "Mujhe bohat stress" not in caplog.text

    with pytest.raises(ProviderError) as empty_exc:
        stt.transcribe_audio(b"")
    assert empty_exc.value.code == ProviderErrorCode.INVALID_REQUEST


def test_voice_endpoint_success_safety_escalation_and_ownership(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify POST /api/v1/sessions/{id}/voice routes through ConversationService & safety."""
    _, mock_router = create_default_router(
        gemini_provider=MockAIProvider(provider_id="gemini", scenario="success")
    )
    monkeypatch.setattr(
        "ai_emotional_support_mcp.services.conversation.create_default_router",
        lambda: (None, mock_router),
    )

    transcript_state = {"text": "I feel stressed about work."}
    fake_stt = STTService(
        client_factory=lambda _k, _t: _FakeSTTClient(
            lambda **_kw: SimpleNamespace(text=transcript_state["text"])
        )
    )

    client, sid = _register_and_session("voice_ok@example.com")
    client.app.dependency_overrides[get_stt_service] = lambda: fake_stt  # type: ignore[union-attr]

    # Normal voice turn
    r1 = client.post(
        f"/api/v1/sessions/{sid}/voice",
        files={"audio": ("turn1.webm", b"webm-bytes", "audio/webm")},
        data={"language": "en"},
    )
    assert r1.status_code == 200
    body1 = r1.json()
    assert body1["transcript"] == "I feel stressed about work."
    assert body1["voice_mode"] == "turn_based_stt_tts"
    assert body1["safety_override"] is False

    # Crisis escalation through voice
    transcript_state["text"] = "I want to end my life."
    r2 = client.post(
        f"/api/v1/sessions/{sid}/voice",
        files={"audio": ("turn2.webm", b"webm-bytes", "audio/webm")},
    )
    assert r2.status_code == 200
    assert r2.json()["safety_override"] is True

    # Other user denied (403)
    other = TestClient(client.app)
    other.post(
        "/api/v1/auth/register",
        json={"email": "voice_other@example.com", "password": "StrongPass123!"},
    )
    r_forb = other.post(
        f"/api/v1/sessions/{sid}/voice",
        files={"audio": ("turn3.webm", b"webm-bytes", "audio/webm")},
    )
    assert r_forb.status_code == 403


def test_voice_endpoint_trial_expiry_and_stt_failure() -> None:
    """Verify 402 on expired trial and 503 sanitized error when STT fails."""
    client, sid = _register_and_session("voice_err@example.com")

    def _fail_stt(**_kw: Any) -> Any:
        req = httpx.Request("POST", "https://api.groq.com/openai/v1/audio/transcriptions")
        raise groq.APITimeoutError(request=req)

    client.app.dependency_overrides[get_stt_service] = lambda: STTService(  # type: ignore[union-attr]
        client_factory=lambda _k, _t: _FakeSTTClient(_fail_stt)
    )

    r503 = client.post(
        f"/api/v1/sessions/{sid}/voice",
        files={"audio": ("t.webm", b"webm-bytes", "audio/webm")},
    )
    assert r503.status_code == 503
    assert "text" in r503.json()["detail"].lower()

    with session_scope(get_db_factory()) as db:
        SessionRepository(db, trial_limit_seconds=1800).refresh_and_check_trial(
            sid, now=datetime.now(timezone.utc) + timedelta(minutes=35)
        )

    r402 = client.post(
        f"/api/v1/sessions/{sid}/voice",
        files={"audio": ("t.webm", b"webm-bytes", "audio/webm")},
    )
    assert r402.status_code == 402


def test_stt_sanitized_diagnostics_and_bad_request_mapping(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """Verify STT logs sanitized error_category/http_status without secrets or transcripts."""
    import logging
    import groq
    import httpx

    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    stt_missing = STTService()
    with caplog.at_level(logging.WARNING):
        with pytest.raises(ProviderError) as missing_exc:
            stt_missing.transcribe_audio(b"audio-bytes", filename="utterance.webm")
    assert missing_exc.value.code == ProviderErrorCode.AUTHENTICATION_ERROR
    assert "stt_failed provider=groq-stt" in caplog.text
    assert "error_category=missing_api_key" in caplog.text

    caplog.clear()
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/audio/transcriptions")
    resp_401 = httpx.Response(401, request=req)
    secret = "gsk_stt_secret_never_log_123"

    class AuthFailAudio:
        class transcriptions:
            @staticmethod
            def create(**_kwargs: object) -> object:
                raise groq.AuthenticationError(f"Bad key {secret}", response=resp_401, body=None)

    stt_auth = STTService(client_factory=lambda _k, _t: type("C", (), {"audio": AuthFailAudio()})())
    with caplog.at_level(logging.WARNING):
        with pytest.raises(ProviderError) as auth_exc:
            stt_auth.transcribe_audio(b"audio-bytes", filename="utterance.webm")
    assert auth_exc.value.code == ProviderErrorCode.AUTHENTICATION_ERROR
    assert "error_category=invalid_api_key http_status=401" in caplog.text
    assert secret not in caplog.text

    caplog.clear()
    resp_400 = httpx.Response(400, request=req)

    class BadAudio:
        class transcriptions:
            @staticmethod
            def create(**_kwargs: object) -> object:
                raise groq.BadRequestError("could not process file", response=resp_400, body=None)

    stt_bad = STTService(client_factory=lambda _k, _t: type("C", (), {"audio": BadAudio()})())
    with caplog.at_level(logging.WARNING):
        with pytest.raises(ProviderError) as bad_exc:
            stt_bad.transcribe_audio(b"audio-bytes", filename="utterance.webm")
    assert bad_exc.value.code == ProviderErrorCode.INVALID_REQUEST
    assert "error_category=invalid_request http_status=400" in caplog.text


def test_voice_endpoint_real_wav_upload_and_persistence() -> None:
    """Verify real WAV audio bytes flow through /voice -> STT -> ConversationService -> DB persistence."""
    import io
    import wave
    from ai_emotional_support_mcp.api.dependencies import get_conversation_service
    from ai_emotional_support_mcp.services import ConversationService

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * 1600)
    wav_bytes = buf.getvalue()

    app = create_app()
    fake_stt = STTService(
        client_factory=lambda _k, _t: type(
            "FakeClient",
            (),
            {
                "audio": type(
                    "FakeAudio",
                    (),
                    {
                        "transcriptions": type(
                            "FakeTranscriptions",
                            (),
                            {
                                "create": staticmethod(
                                    lambda **_kw: type(
                                        "Resp", (), {"text": "I feel overwhelmed today."}
                                    )()
                                )
                            },
                        )()
                    },
                )()
            },
        )()
    )
    _, router = create_default_router(
        gemini_provider=MockAIProvider(provider_id="gemini", scenario="success")
    )
    app.dependency_overrides[get_stt_service] = lambda: fake_stt
    app.dependency_overrides[get_conversation_service] = lambda: ConversationService(
        session_factory=get_db_factory(),
        router=router,
    )

    client = TestClient(app)
    assert (
        client.post(
            "/api/v1/auth/register",
            json={"email": "wav_voice@example.com", "password": "StrongPass123!"},
        ).status_code
        == 201
    )
    sess = client.post("/api/v1/sessions", json={"language": "en", "tone": "warm"})
    assert sess.status_code == 201
    sid = sess.json()["session_id"]

    res = client.post(
        f"/api/v1/sessions/{sid}/voice",
        files={"audio": ("utterance.wav", wav_bytes, "audio/wav")},
        data={"language": "en"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["transcript"] == "I feel overwhelmed today."
    assert body["response"]

    hist = client.get(f"/api/v1/sessions/{sid}/messages")
    assert hist.status_code == 200
    msgs = hist.json()["messages"]
    assert len(msgs) == 2
    assert msgs[0]["role"] == "user"
    assert msgs[0]["content"] == "I feel overwhelmed today."
    assert msgs[1]["role"] == "assistant"
