import { useCallback, useEffect, useRef, useState } from "react";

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

  const streamRef = useRef<MediaStream | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const rafRef = useRef<number | null>(null);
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
    setMicError(null);
    stopSpeech();

    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setMicError("Your browser does not support microphone recording. Please use text input.");
      setStatus("error");
      return;
    }

    setVoiceActive(true);
    setStatus("requesting_mic");

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;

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
      setStatus("error");
      if (err instanceof DOMException && err.name === "NotAllowedError") {
        setMicError(
          "Microphone permission was denied. Allow microphone access in your browser settings or continue with text."
        );
      } else if (err instanceof DOMException && err.name === "NotFoundError") {
        setMicError("No microphone device was found. Please connect a mic or continue with text.");
      } else {
        setMicError("Unable to access microphone. You can continue using text.");
      }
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

  return {
    voiceActive,
    status,
    muted,
    micError,
    startListening,
    stopListeningAndSend,
    interruptSpeaking: stopSpeech,
    toggleMute,
    endVoiceSession,
  };
}
