import React, { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import {
  AlertTriangle,
  Clock,
  Mic,
  PhoneOff,
  Send,
  Square,
  Volume2,
  VolumeX,
  XCircle,
} from "lucide-react";
import {
  apiClient,
  ApiError,
  ConversationMessage,
  SessionInfo,
} from "../api/client";
import { useVoiceSupport } from "../hooks/useVoiceSupport";

export function ConversationPage() {
  const { sessionId } = useParams<{ sessionId: string }>();
  const [session, setSession] = useState<SessionInfo | null>(null);
  const [messages, setMessages] = useState<ConversationMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [safetyOverride, setSafetyOverride] = useState(false);

  const loadData = useCallback(async () => {
    if (!sessionId) return;
    try {
      const [sess, hist] = await Promise.all([
        apiClient.getSession(sessionId),
        apiClient.getMessages(sessionId),
      ]);
      setSession(sess);
      setMessages(hist.messages);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load conversation.");
    } finally {
      setLoading(false);
    }
  }, [sessionId]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleVoiceUtterance = useCallback(
    async (audioBlob: Blob): Promise<string | null> => {
      if (!sessionId) return null;
      setError(null);
      try {
        const res = await apiClient.sendVoiceTurn(
          sessionId,
          audioBlob,
          session?.language
        );
        setSafetyOverride(res.safety_override);
        setSession((prev) =>
          prev
            ? {
                ...prev,
                journey_phase: res.journey_phase,
                trial_remaining_seconds: res.trial_remaining_seconds,
              }
            : prev
        );
        const hist = await apiClient.getMessages(sessionId);
        setMessages(hist.messages);
        return res.response;
      } catch (err) {
        if (err instanceof ApiError && err.status === 402) {
          setSession((prev) =>
            prev ? { ...prev, active: false, status: "expired", trial_remaining_seconds: 0 } : prev
          );
        }
        setError(err instanceof ApiError ? err.message : "Voice turn failed. You can use text.");
        return null;
      }
    },
    [session?.language, sessionId]
  );

  const voice = useVoiceSupport({
    language: session?.language || "en",
    onUtteranceReady: handleVoiceUtterance,
  });

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!sessionId || !input.trim() || sending) return;
    setError(null);
    setSending(true);
    const text = input.trim();

    try {
      const res = await apiClient.sendMessage(sessionId, text, session?.language);
      setInput("");
      setSafetyOverride(res.safety_override);
      setSession((prev) =>
        prev
          ? {
              ...prev,
              journey_phase: res.journey_phase,
              trial_remaining_seconds: res.trial_remaining_seconds,
            }
          : prev
      );
      const hist = await apiClient.getMessages(sessionId);
      setMessages(hist.messages);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to send message.");
    } finally {
      setSending(false);
    }
  };

  const handleCloseSession = async () => {
    if (!sessionId) return;
    voice.endVoiceSession();
    try {
      const closed = await apiClient.closeSession(sessionId);
      setSession(closed);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not close session.");
    }
  };

  if (loading) {
    return <p className="text-sm text-[#5A635E] py-8">Loading session...</p>;
  }

  const voiceStatusLabel: Record<string, string> = {
    idle: voice.voiceActive ? "Voice ready (tap mic to speak)" : "Text & Voice ready",
    requesting_mic: "Requesting microphone access...",
    listening: "Listening... (pauses automatically when you finish)",
    processing: "Transcribing & thinking...",
    speaking: "Speaking response... (tap mic to interrupt)",
    error: "Microphone unavailable — text fallback active",
  };

  return (
    <div className="space-y-5">
      {session && (
        <div className="rounded-2xl bg-white border border-[#E6E1D6] px-5 py-4 flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-0.5">
            <p className="text-xs text-[#6F5C7E] font-medium">
              Phase: {session.journey_phase} • Status: {session.status}
            </p>
            <p className="text-xs text-[#5A635E] flex items-center gap-1.5">
              <Clock className="w-3.5 h-3.5 text-[#4F6F60]" />
              <span>
                Trial remaining: {Math.ceil(session.trial_remaining_seconds / 60)} min (
                {session.trial_remaining_seconds}s)
              </span>
            </p>
          </div>
          {session.active && (
            <button
              type="button"
              onClick={handleCloseSession}
              className="text-xs px-3 py-1.5 rounded-full border border-[#E6E1D6] text-[#5A635E] hover:text-[#242926] inline-flex items-center gap-1 cursor-pointer"
            >
              <XCircle className="w-3.5 h-3.5" />
              <span>Close Session</span>
            </button>
          )}
        </div>
      )}

      {/* Voice Experience Card with Central Animated Voice Orb */}
      {session?.active && (
        <div className="rounded-3xl bg-[#F6F3FA] border border-[#E2D9EC] p-5 sm:p-6 space-y-4 shadow-2xs">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-center gap-4">
              {/* Animated Voice Orb */}
              <button
                type="button"
                onClick={() => {
                  if (voice.status === "listening") {
                    voice.stopListeningAndSend();
                  } else if (voice.status !== "processing" && voice.status !== "requesting_mic") {
                    void voice.startListening();
                  }
                }}
                aria-label={voice.status === "listening" ? "Stop listening" : "Start voice"}
                className="relative w-16 h-16 shrink-0 rounded-full flex items-center justify-center cursor-pointer focus:outline-none focus:ring-2 focus:ring-[#4F6F60]/40"
              >
                {(voice.status === "listening" || voice.status === "speaking") && (
                  <span
                    className={`absolute inset-0 rounded-full animate-sukun-ripple ${
                      voice.status === "listening" ? "bg-[#4F6F60]/30" : "bg-[#7A688A]/30"
                    }`}
                  />
                )}
                <span
                  className={`relative w-14 h-14 rounded-full flex items-center justify-center transition-all duration-300 animate-sukun-breathe ${
                    voice.status === "listening"
                      ? "bg-[#1E352B] text-[#FAF7F2]"
                      : voice.status === "speaking"
                      ? "bg-[#6F5C7E] text-[#FAF7F2]"
                      : voice.status === "processing"
                      ? "bg-[#F9EDE4] text-[#8B5A3C] border border-[#E8CBB8]"
                      : voice.status === "error"
                      ? "bg-[#FDF2F2] text-[#8F3535] border border-[#F3D1D1]"
                      : "bg-[#E8F0EC] text-[#1E352B] border border-[#C9DBD1]"
                  }`}
                >
                  {voice.status === "listening" ? (
                    <span className="flex items-center gap-1 h-5" aria-hidden="true">
                      <span className="w-1 h-4 rounded-full bg-current animate-sukun-wave" />
                      <span className="w-1 h-5 rounded-full bg-current animate-sukun-wave [animation-delay:150ms]" />
                      <span className="w-1 h-3 rounded-full bg-current animate-sukun-wave [animation-delay:300ms]" />
                      <span className="w-1 h-5 rounded-full bg-current animate-sukun-wave [animation-delay:450ms]" />
                    </span>
                  ) : voice.status === "speaking" ? (
                    <Volume2 className="w-6 h-6" />
                  ) : (
                    <Mic className="w-6 h-6" />
                  )}
                </span>
              </button>

              <div className="space-y-1">
                <div className="flex items-center gap-2 text-xs">
                  <span
                    className={`w-2 h-2 rounded-full ${
                      voice.status === "listening"
                        ? "bg-[#4F6F60] animate-pulse"
                        : voice.status === "speaking"
                        ? "bg-[#6F5C7E] animate-pulse"
                        : voice.status === "error"
                        ? "bg-[#8F3535]"
                        : "bg-[#8A9991]"
                    }`}
                  />
                  <span className="font-medium text-[#1E352B] text-sm">
                    {voiceStatusLabel[voice.status]}
                  </span>
                </div>
                <p className="text-xs text-[#51635A]">
                  Tap the orb or Speak button to talk naturally. Text chat is always available below.
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => void voice.runDiagnostic()}
                disabled={voice.diagnosticRunning || voice.status === "requesting_mic"}
                className="min-h-[38px] px-3 py-1.5 rounded-full border border-[#E2D9EC] bg-white text-xs text-[#51635A] hover:text-[#1E352B] disabled:opacity-50 inline-flex items-center gap-1 cursor-pointer"
              >
                <span>{voice.diagnosticRunning ? "Checking mic..." : "Run microphone diagnostic"}</span>
              </button>

              <button
                type="button"
                onClick={voice.toggleMute}
                className="min-h-[38px] px-3 py-1.5 rounded-full border border-[#E2D9EC] bg-white text-xs text-[#51635A] hover:text-[#1E352B] inline-flex items-center gap-1 cursor-pointer"
              >
                {voice.muted ? <VolumeX className="w-3.5 h-3.5" /> : <Volume2 className="w-3.5 h-3.5" />}
                <span>{voice.muted ? "Unmute" : "Mute"}</span>
              </button>

              {voice.status === "speaking" && (
                <button
                  type="button"
                  onClick={voice.interruptSpeaking}
                  className="min-h-[38px] px-3 py-1.5 rounded-full bg-[#6F5C7E] text-white text-xs inline-flex items-center gap-1 cursor-pointer"
                >
                  <Square className="w-3 h-3" />
                  <span>Interrupt</span>
                </button>
              )}

              {voice.voiceActive && (
                <button
                  type="button"
                  onClick={voice.endVoiceSession}
                  className="min-h-[38px] px-3 py-1.5 rounded-full border border-[#F3D1D1] bg-white text-xs text-[#8F3535] inline-flex items-center gap-1 cursor-pointer"
                >
                  <PhoneOff className="w-3.5 h-3.5" />
                  <span>End Voice</span>
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {voice.micError && (
        <div className="rounded-xl bg-[#FDF7ED] border border-[#EAD9BC] px-4 py-3 text-xs text-[#6B4E23] flex flex-wrap items-center justify-between gap-2">
          <span>{voice.micError}</span>
          {session?.active && (
            <button
              type="button"
              onClick={() => void voice.retryMicrophone()}
              disabled={voice.status === "requesting_mic"}
              className="px-3 py-1.5 rounded-full bg-white border border-[#EAD9BC] text-[#6B4E23] font-medium hover:bg-[#FAF1E1] disabled:opacity-50 cursor-pointer shrink-0"
            >
              {voice.status === "requesting_mic" ? "Requesting..." : "Retry microphone"}
            </button>
          )}
        </div>
      )}

      {voice.diagnostic && (
        <div className="rounded-xl bg-[#FAF8F4] border border-[#E6E1D6] px-4 py-3 text-xs text-[#242926] space-y-1.5">
          <p className="font-medium text-[#4F6F60]">Microphone Diagnostic (privacy-safe)</p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-x-4 gap-y-1 text-[#5A635E]">
            <span>isSecureContext: <strong className="text-[#242926]">{String(voice.diagnostic.isSecureContext)}</strong></span>
            <span>mediaDevices: <strong className="text-[#242926]">{String(voice.diagnostic.hasMediaDevices)}</strong></span>
            <span>getUserMedia: <strong className="text-[#242926]">{String(voice.diagnostic.hasGetUserMedia)}</strong></span>
            <span>enumerateDevices: <strong className="text-[#242926]">{String(voice.diagnostic.hasEnumerateDevices)}</strong></span>
            <span>permissionState: <strong className="text-[#242926]">{voice.diagnostic.permissionState}</strong></span>
            <span>audioinput count: <strong className="text-[#242926]">{voice.diagnostic.audioInputCount === null ? "unavailable" : voice.diagnostic.audioInputCount}</strong></span>
            <span>track: <strong className="text-[#242926]">{voice.diagnostic.trackState ? `readyState=${voice.diagnostic.trackState.readyState}, enabled=${voice.diagnostic.trackState.enabled}, muted=${voice.diagnostic.trackState.muted}` : "none"}</strong></span>
            <span>error: <strong className="text-[#242926]">{voice.diagnostic.errorName ? `${voice.diagnostic.errorName} (${voice.diagnostic.errorCategory})` : "none"}</strong></span>
            <span>stage: <strong className="text-[#242926]">{voice.diagnostic.stage}</strong></span>
          </div>
        </div>
      )}

      {safetyOverride && (
        <div className="rounded-2xl bg-[#FDF2F2] border border-[#F3D1D1] p-4 flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 text-[#8F3535] shrink-0 mt-0.5" />
          <div className="text-sm text-[#6E2525] space-y-1">
            <p className="font-medium">Immediate Safety Support</p>
            <p>
              Please contact your local emergency services, a crisis helpline, or a trusted person
              who can be with you right now. This AI companion cannot contact emergency services on
              your behalf.
            </p>
          </div>
        </div>
      )}

      {error && (
        <div className="rounded-xl bg-[#FDF2F2] border border-[#F3D1D1] px-4 py-3 text-sm text-[#8F3535]">
          {error}
        </div>
      )}

      <div className="rounded-3xl bg-white border border-[#E6E1D6] p-4 sm:p-6 min-h-[42dvh] max-h-[56dvh] sm:min-h-[340px] sm:max-h-[500px] overflow-y-auto space-y-4">
        {messages.length === 0 ? (
          <p className="text-sm text-[#5A635E] text-center py-12">
            Speak using the microphone or type below whenever you are ready.
          </p>
        ) : (
          messages.map((m) => (
            <div
              key={m.id}
              className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}
            >
              <div
                className={`max-w-[82%] rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap ${
                  m.role === "user"
                    ? "bg-[#1E352B] text-[#FAF7F2]"
                    : "bg-[#F5F1E9] text-[#1E352B] border border-[#E7E0D4]"
                }`}
              >
                {m.content}
              </div>
            </div>
          ))
        )}
      </div>

      <form onSubmit={handleSend} className="flex flex-col sm:flex-row sm:items-end gap-2.5">
        <textarea
          rows={2}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={!session?.active || sending}
          placeholder={
            session?.active
              ? "Write your message (or tap Speak)..."
              : "This session has ended or its 30-minute trial expired."
          }
          className="w-full sm:flex-1 rounded-2xl border border-[#E6E1D6] bg-white px-4 py-3 text-base sm:text-sm resize-none focus:outline-none focus:ring-2 focus:ring-[#4F6F60]/30 disabled:bg-[#F5F2EB]"
        />
        <div className="flex items-center gap-2 sm:shrink-0">
          {voice.status === "listening" ? (
            <button
              type="button"
              onClick={voice.stopListeningAndSend}
              className="flex-1 sm:flex-initial min-h-[44px] px-4 py-2.5 rounded-2xl bg-[#6F5C7E] text-white hover:bg-[#5D4C6B] transition-colors inline-flex items-center justify-center gap-1.5 text-sm font-medium cursor-pointer"
            >
              <Square className="w-4 h-4" />
              <span>Stop</span>
            </button>
          ) : (
            <button
              type="button"
              onClick={() => void voice.startListening()}
              disabled={
                !session?.active ||
                sending ||
                voice.status === "processing" ||
                voice.status === "requesting_mic"
              }
              className="flex-1 sm:flex-initial min-h-[44px] px-4 py-2.5 rounded-2xl border border-[#E2DCEB] bg-[#F6F4FA] text-[#6F5C7E] hover:bg-[#EDE8F5] disabled:opacity-50 transition-colors inline-flex items-center justify-center gap-1.5 text-sm font-medium cursor-pointer"
            >
              <Mic className="w-4 h-4" />
              <span>{voice.status === "requesting_mic" ? "Allow mic..." : "Speak"}</span>
            </button>
          )}
          <button
            type="submit"
            disabled={!session?.active || sending || !input.trim()}
            className="flex-1 sm:flex-initial min-h-[44px] px-5 py-2.5 rounded-2xl bg-[#1E352B] text-[#FAF7F2] hover:bg-[#2C4B3D] disabled:opacity-50 transition-colors inline-flex items-center justify-center gap-1.5 text-sm font-medium cursor-pointer"
          >
            <Send className="w-4 h-4" />
            <span>{sending ? "Sending..." : "Send"}</span>
          </button>
        </div>
      </form>
    </div>
  );
}
