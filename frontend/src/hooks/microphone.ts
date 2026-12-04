export type MicrophoneErrorCode =
  | "NotAllowedError"
  | "NotFoundError"
  | "NotReadableError"
  | "OverconstrainedError"
  | "SecurityError"
  | "AbortError"
  | "UnsupportedError"
  | "UnknownError";

export interface ClassifiedMicrophoneError {
  code: MicrophoneErrorCode;
  message: string;
}

export interface MediaDevicesLike {
  getUserMedia?: (constraints: MediaStreamConstraints) => Promise<MediaStream>;
  enumerateDevices?: () => Promise<MediaDeviceInfo[]>;
  addEventListener?: (type: string, listener: EventListenerOrEventListenerObject) => void;
  removeEventListener?: (type: string, listener: EventListenerOrEventListenerObject) => void;
}

export interface AcquiredMicrophone {
  stream: MediaStream;
  track: MediaStreamTrack;
  audioInputs: MediaDeviceInfo[];
}

export interface AcquireMicrophoneDeps {
  mediaDevices?: MediaDevicesLike | null;
  isSecureContext?: boolean;
  hasMediaRecorder?: boolean;
}

function createNamedError(name: MicrophoneErrorCode, message: string): Error {
  const err = new Error(message);
  err.name = name;
  return err;
}

function extractErrorName(err: unknown): string {
  if (err && typeof err === "object" && "name" in err) {
    return String((err as { name?: unknown }).name || "");
  }
  return "";
}

export function classifyMicrophoneError(err: unknown): ClassifiedMicrophoneError {
  const name = extractErrorName(err);

  if (name === "NotAllowedError" || name === "PermissionDeniedError") {
    return {
      code: "NotAllowedError",
      message:
        "Microphone permission was denied. Allow microphone access in your browser settings or continue with text.",
    };
  }
  if (name === "NotFoundError" || name === "DevicesNotFoundError") {
    return {
      code: "NotFoundError",
      message: "No microphone device was found. Please connect a mic or continue with text.",
    };
  }
  if (name === "NotReadableError" || name === "TrackStartError") {
    return {
      code: "NotReadableError",
      message:
        "Your microphone is busy or unavailable in another app. Close other apps using the mic and retry, or continue with text.",
    };
  }
  if (name === "OverconstrainedError" || name === "ConstraintNotSatisfiedError") {
    return {
      code: "OverconstrainedError",
      message:
        "Your microphone does not support the requested audio settings. Please retry or continue with text.",
    };
  }
  if (name === "SecurityError") {
    return {
      code: "SecurityError",
      message:
        "Microphone access is blocked by browser security settings or requires HTTPS. Please check site permissions or continue with text.",
    };
  }
  if (name === "AbortError") {
    return {
      code: "AbortError",
      message: "Microphone initialization was interrupted. Please retry or continue with text.",
    };
  }
  if (name === "UnsupportedError") {
    return {
      code: "UnsupportedError",
      message: "Your browser does not support microphone recording. Please use text input.",
    };
  }
  return {
    code: "UnknownError",
    message: "Unable to access microphone. Please retry or continue using text.",
  };
}

/**
 * Request microphone permission via getUserMedia({ audio: true }) first,
 * verify the resulting audio track is live, and only then enumerate devices.
 */
export async function acquireMicrophoneStream(
  deps: AcquireMicrophoneDeps = {}
): Promise<AcquiredMicrophone> {
  const isSecure =
    deps.isSecureContext ?? (typeof window === "undefined" ? true : window.isSecureContext);
  if (!isSecure) {
    throw createNamedError("SecurityError", "Microphone access requires a secure HTTPS context.");
  }

  const mediaDevices =
    deps.mediaDevices !== undefined
      ? deps.mediaDevices
      : typeof navigator !== "undefined"
      ? navigator.mediaDevices
      : null;

  const hasMediaRecorder =
    deps.hasMediaRecorder ?? (typeof MediaRecorder !== "undefined");

  if (!mediaDevices?.getUserMedia || !hasMediaRecorder) {
    throw createNamedError(
      "UnsupportedError",
      "MediaDevices getUserMedia or MediaRecorder is unavailable."
    );
  }

  // Always request permission via getUserMedia before calling enumerateDevices().
  const stream = await mediaDevices.getUserMedia({ audio: true });
  const audioTracks =
    typeof stream.getAudioTracks === "function" ? stream.getAudioTracks() : stream.getTracks();

  if (!audioTracks || audioTracks.length === 0) {
    stream.getTracks().forEach((t) => t.stop());
    throw createNamedError("NotFoundError", "No live audio track returned.");
  }

  const liveTrack = audioTracks.find((t) => t.readyState === "live");
  if (!liveTrack) {
    stream.getTracks().forEach((t) => t.stop());
    throw createNamedError("NotReadableError", "Audio track is not live.");
  }

  let audioInputs: MediaDeviceInfo[] = [];
  if (typeof mediaDevices.enumerateDevices === "function") {
    try {
      const devices = await mediaDevices.enumerateDevices();
      audioInputs = devices.filter((d) => d.kind === "audioinput");
    } catch {
      // Do not fail an active live stream if enumerateDevices throws.
    }
  }

  return { stream, track: liveTrack, audioInputs };
}
