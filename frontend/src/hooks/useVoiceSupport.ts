import { useCallback, useEffect, useRef, useState } from "react";
import {
  acquireMicrophoneStream,
  classifyMicrophoneError,
  MicrophoneDiagnosticResult,
  MicrophoneErrorCode,
  runMicrophoneDiagnostic,
} from "./microphone";

export type VoiceStatus =
  | "idle"
  | "requesting_mic"
  | "listening"
  | "processing"
  | "speaking"
  | "error";

interface UseVoiceSupportOptions {
  language: string;
  onUtteranceReady: (audioBlob: Blob) => Promise<string | null>;
}

export function useVoiceSupport({
  language,
  onUtteranceReady,
}: UseVoiceSupportOptions) {
  const [voiceActive, setVoiceActive] = useState(false);
  const [status, setStatus] = useState<VoiceStatus>("idle");
  const [muted, setMuted] = useState(false);
  const [micError, setMicError] = useState<string | null>(null);
  const [micErrorCode, setMicErrorCode] = useState<MicrophoneErrorCode | null>(null);
  const [diagnostic, setDiagnostic] = useState<MicrophoneDiagnosticResult | null>(null);
  const [diagnosticRunning, setDiagnosticRunning] = useState(false);

  const streamRef = useRef<MediaStream | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const rafRef = useRef<number | null>(null);
  const requestingRef = useRef(false);
  const mutedRef = useRef(muted);
  mutedRef.current = muted;

  const stopSpeech = useCallback(() => {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
  }, []);

  const cleanupAudio = useCallback(() => {
    if (rafRef.current !== null) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      try {
        recorderRef.current.stop();
      } catch {
        // ignore
      }
    }
    recorderRef.current = null;
    if (audioCtxRef.current) {
      void audioCtxRef.current.close().catch(() => undefined);
      audioCtxRef.current = null;
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
  }, []);

  useEffect(() => {
    const mediaDevices = typeof navigator !== "undefined" ? navigator.mediaDevices : undefined;
    if (!mediaDevices?.addEventListener) return;

    const handleDeviceChange = async () => {
      if (micErrorCode !== "NotFoundError") return;
      try {
        const devices = await mediaDevices.enumerateDevices?.();
        const hasMic = devices?.some((d) => d.kind === "audioinput");
        if (hasMic) {
          setMicError(null);
          setMicErrorCode(null);
          setStatus("idle");
        }
      } catch {
        // Ignore devicechange enumeration failures; user can still click Retry.
      }
    };

    mediaDevices.addEventListener("devicechange", handleDeviceChange);
    return () => {
      mediaDevices.removeEventListener?.("devicechange", handleDeviceChange);
    };
  }, [micErrorCode]);

  useEffect(() => {
    return () => {
      stopSpeech();
      cleanupAudio();
    };
  }, [cleanupAudio, stopSpeech]);

  const speakText = useCallback(
    (text: string) => {
      if (mutedRef.current) {
        setStatus("idle");
        return;
      }
      if (typeof window === "undefined" || !("speechSynthesis" in window)) {
        setStatus("idle");
        return;
      }
      stopSpeech();
      const utterance = new SpeechSynthesisUtterance(text);
      const targetLang = language.startsWith("ur") ? "ur-PK" : "en-US";
      utterance.lang = targetLang;
      const voices = window.speechSynthesis.getVoices();
      const match = voices.find((v) =>
        v.lang.toLowerCase().startsWith(language.startsWith("ur") ? "ur" : "en")
      );
      if (match) utterance.voice = match;
      utterance.rate = 0.96;
      utterance.onstart = () => setStatus("speaking");
      utterance.onend = () => setStatus("idle");
      utterance.onerror = () => setStatus("idle");
      window.speechSynthesis.speak(utterance);
    },
    [language, stopSpeech]
  );

  const startListening = useCallback(async () => {
    if (requestingRef.current) return;
    requestingRef.current = true;
    setMicError(null);
    setMicErrorCode(null);
    stopSpeech();
    cleanupAudio();
    setStatus("requesting_mic");

    try {
      const { stream } = await acquireMicrophoneStream();
      streamRef.current = stream;
      setVoiceActive(true);

      const recorder = new MediaRecorder(stream);
      recorderRef.current = recorder;
      chunksRef.current = [];

      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };

      recorder.onstop = async () => {
        const blob = new Blob(chunksRef.current, {
          type: recorder.mimeType || "audio/webm",
        });
        chunksRef.current = [];
        cleanupAudio();

        if (blob.size < 256) {
          setStatus("idle");
          return;
        }

        setStatus("processing");
        const reply = await onUtteranceReady(blob);
        if (reply) {
          speakText(reply);
        } else {
          setStatus("idle");
        }
      };

      recorder.start();
      setStatus("listening");

      // Speech Activity Detection (auto-stop after 1.6s of silence following speech)
      const audioCtx = new AudioContext();
      audioCtxRef.current = audioCtx;
      if (audioCtx.state === "suspended") {
        await audioCtx.resume();
      }
      const source = audioCtx.createMediaStreamSource(stream);
      const analyser = audioCtx.createAnalyser();
      analyser.fftSize = 512;
      source.connect(analyser);
      const data = new Uint8Array(analyser.frequencyBinCount);

      let heardSpeech = false;
      let silenceStartedAt: number | null = null;

      const checkVolume = () => {
        if (!recorderRef.current || recorderRef.current.state !== "recording") return;
        analyser.getByteFrequencyData(data);
        const avg = data.reduce((a, b) => a + b, 0) / data.length;
        const now = performance.now();

        if (avg > 12) {
          heardSpeech = true;
          silenceStartedAt = null;
        } else if (heardSpeech) {
          if (silenceStartedAt === null) {
            silenceStartedAt = now;
          } else if (now - silenceStartedAt > 1600) {
            recorderRef.current.stop();
            return;
          }
        }
        rafRef.current = requestAnimationFrame(checkVolume);
      };
      rafRef.current = requestAnimationFrame(checkVolume);
    } catch (err) {
      cleanupAudio();
      setVoiceActive(false);
      setStatus("error");
      const classified = classifyMicrophoneError(err);
      setMicErrorCode(classified.code);
      setMicError(classified.message);
    } finally {
      requestingRef.current = false;
    }
  }, [cleanupAudio, onUtteranceReady, speakText, stopSpeech]);

  const stopListeningAndSend = useCallback(() => {
    if (recorderRef.current && recorderRef.current.state === "recording") {
      recorderRef.current.stop();
    }
  }, []);

  const toggleMute = useCallback(() => {
    setMuted((prev) => {
      const next = !prev;
      if (next) stopSpeech();
      return next;
    });
  }, [stopSpeech]);

  const endVoiceSession = useCallback(() => {
    stopSpeech();
    cleanupAudio();
    setVoiceActive(false);
    setStatus("idle");
  }, [cleanupAudio, stopSpeech]);

  const runDiagnostic = useCallback(async () => {
    if (diagnosticRunning || requestingRef.current) return;
    setDiagnosticRunning(true);
    try {
      stopSpeech();
      cleanupAudio();
      const result = await runMicrophoneDiagnostic();
      setDiagnostic(result);
    } finally {
      setDiagnosticRunning(false);
    }
  }, [cleanupAudio, diagnosticRunning, stopSpeech]);

  return {
    voiceActive,
    status,
    muted,
    micError,
    micErrorCode,
    diagnostic,
    diagnosticRunning,
    runDiagnostic,
    startListening,
    retryMicrophone: startListening,
    stopListeningAndSend,
    interruptSpeaking: stopSpeech,
    toggleMute,
    endVoiceSession,
  };
}
