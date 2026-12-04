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
  permissionsQuery?: (descriptor: { name: string }) => Promise<{ state: string }>;
}

export interface MicrophoneDiagnosticResult {
  isSecureContext: boolean;
  hasMediaDevices: boolean;
  hasGetUserMedia: boolean;
  hasEnumerateDevices: boolean;
  permissionState: string;
  audioInputCount: number | null;
  trackState: {
    readyState: string;
    enabled: boolean;
    muted: boolean;
  } | null;
  errorName: string | null;
  errorCategory: MicrophoneErrorCode | "none";
  stage: "preflight" | "getUserMedia" | "trackCheck" | "enumerateDevices" | "complete";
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

/**
 * Run an explicit, privacy-safe microphone diagnostic without recording audio
 * or exposing device labels, device IDs, or user data.
 */
export async function runMicrophoneDiagnostic(
  deps: AcquireMicrophoneDeps = {}
): Promise<MicrophoneDiagnosticResult> {
  const isSecureContext =
    deps.isSecureContext ?? (typeof window === "undefined" ? true : window.isSecureContext);
  const mediaDevices =
    deps.mediaDevices !== undefined
      ? deps.mediaDevices
      : typeof navigator !== "undefined"
      ? navigator.mediaDevices
      : null;

  const hasMediaDevices = Boolean(mediaDevices);
  const hasGetUserMedia = Boolean(mediaDevices?.getUserMedia);
  const hasEnumerateDevices = Boolean(mediaDevices?.enumerateDevices);

  let permissionState = "unsupported";
  const queryFn =
    deps.permissionsQuery ??
    (typeof navigator !== "undefined" && navigator.permissions?.query
      ? (desc: { name: string }) =>
          navigator.permissions.query(desc as PermissionDescriptor)
      : undefined);

  if (queryFn) {
    try {
      const perm = await queryFn({ name: "microphone" });
      permissionState = String(perm.state || "unknown");
    } catch {
      permissionState = "unsupported";
    }
  }

  if (!isSecureContext) {
    return {
      isSecureContext,
      hasMediaDevices,
      hasGetUserMedia,
      hasEnumerateDevices,
      permissionState,
      audioInputCount: null,
      trackState: null,
      errorName: "SecurityError",
      errorCategory: "SecurityError",
      stage: "preflight",
    };
  }

  if (!hasGetUserMedia || !mediaDevices?.getUserMedia) {
    return {
      isSecureContext,
      hasMediaDevices,
      hasGetUserMedia,
      hasEnumerateDevices,
      permissionState,
      audioInputCount: null,
      trackState: null,
      errorName: "UnsupportedError",
      errorCategory: "UnsupportedError",
      stage: "preflight",
    };
  }

  let stream: MediaStream | null = null;
  try {
    stream = await mediaDevices.getUserMedia({ audio: true });
  } catch (err) {
    const rawName = extractErrorName(err) || "UnknownError";
    const classified = classifyMicrophoneError(err);
    return {
      isSecureContext,
      hasMediaDevices,
      hasGetUserMedia,
      hasEnumerateDevices,
      permissionState,
      audioInputCount: null,
      trackState: null,
      errorName: rawName,
      errorCategory: classified.code,
      stage: "getUserMedia",
    };
  }

  try {
    const audioTracks =
      typeof stream.getAudioTracks === "function" ? stream.getAudioTracks() : stream.getTracks();
    const firstTrack = audioTracks?.[0] ?? null;
    const trackState = firstTrack
      ? {
          readyState: String(firstTrack.readyState || "unknown"),
          enabled: Boolean(firstTrack.enabled),
          muted: Boolean(firstTrack.muted),
        }
      : null;

    let audioInputCount: number | null = null;
    if (typeof mediaDevices.enumerateDevices === "function") {
      try {
        const devices = await mediaDevices.enumerateDevices();
        audioInputCount = devices.filter((d) => d.kind === "audioinput").length;
      } catch {
        audioInputCount = null;
      }
    }

    if (!firstTrack) {
      return {
        isSecureContext,
        hasMediaDevices,
        hasGetUserMedia,
        hasEnumerateDevices,
        permissionState,
        audioInputCount,
        trackState: null,
        errorName: "NotFoundError",
        errorCategory: "NotFoundError",
        stage: "trackCheck",
      };
    }

    if (firstTrack.readyState !== "live") {
      return {
        isSecureContext,
        hasMediaDevices,
        hasGetUserMedia,
        hasEnumerateDevices,
        permissionState,
        audioInputCount,
        trackState,
        errorName: "NotReadableError",
        errorCategory: "NotReadableError",
        stage: "trackCheck",
      };
    }

    return {
      isSecureContext,
      hasMediaDevices,
      hasGetUserMedia,
      hasEnumerateDevices,
      permissionState,
      audioInputCount,
      trackState,
      errorName: null,
      errorCategory: "none",
      stage: "complete",
    };
  } finally {
    stream.getTracks().forEach((t) => t.stop());
  }
}
