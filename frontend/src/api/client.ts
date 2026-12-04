const API_BASE = import.meta.env.PROD
  ? "/api/v1"
  : (import.meta.env.VITE_API_BASE_URL as string | undefined) ||
    "http://127.0.0.1:8000/api/v1";

export interface AuthUser {
  user_id: string;
  email: string | null;
  message: string;
}

export interface SessionInfo {
  session_id: string;
  status: string;
  active: boolean;
  language: string;
  tone: string;
  journey_phase: string;
  duration_seconds: number;
  trial_limit_seconds: number;
  trial_remaining_seconds: number;
  trial_exhausted: boolean;
}

export interface SendMessageResponse {
  status: string;
  session_id: string;
  response: string;
  language: string;
  journey_phase: string;
  response_mode: string;
  safety_category: string;
  safety_override: boolean;
  trial_remaining_seconds: number;
}

export interface ConversationMessage {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  language: string;
  safety_category: string;
  created_at: string;
}

export interface ConversationHistory {
  session_id: string;
  messages: ConversationMessage[];
}

export interface VoiceTurnResponse extends SendMessageResponse {
  transcript: string;
  voice_mode: string;
}

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

let unauthorizedHandler: (() => void) | null = null;

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

function notifyIfUnauthorized(status: number, path: string): void {
  if (
    status === 401 &&
    unauthorizedHandler &&
    path !== "/auth/me" &&
    path !== "/auth/login" &&
    path !== "/auth/register"
  ) {
    unauthorizedHandler();
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(init.headers || {}),
    },
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = (await res.json()) as { detail?: string };
      if (data.detail) detail = data.detail;
    } catch {
      // keep fallback detail
    }
    notifyIfUnauthorized(res.status, path);
    throw new ApiError(res.status, detail);
  }

  return (await res.json()) as T;
}

export const apiClient = {
  register(email: string, password: string): Promise<AuthUser> {
    return request<AuthUser>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  },

  login(email: string, password: string): Promise<AuthUser> {
    return request<AuthUser>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  },

  logout(): Promise<AuthUser> {
    return request<AuthUser>("/auth/logout", { method: "POST" });
  },

  me(): Promise<AuthUser> {
    return request<AuthUser>("/auth/me");
  },

  createSession(payload: {
    language: string;
    tone: string;
    notes: string;
  }): Promise<SessionInfo> {
    return request<SessionInfo>("/sessions", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  listSessions(): Promise<SessionInfo[]> {
    return request<SessionInfo[]>("/sessions");
  },

  getSession(sessionId: string): Promise<SessionInfo> {
    return request<SessionInfo>(`/sessions/${encodeURIComponent(sessionId)}`);
  },

  closeSession(sessionId: string): Promise<SessionInfo> {
    return request<SessionInfo>(
      `/sessions/${encodeURIComponent(sessionId)}/close`,
      { method: "POST" }
    );
  },

  getMessages(sessionId: string): Promise<ConversationHistory> {
    return request<ConversationHistory>(
      `/sessions/${encodeURIComponent(sessionId)}/messages`
    );
  },

  sendMessage(
    sessionId: string,
    message: string,
    language?: string
  ): Promise<SendMessageResponse> {
    return request<SendMessageResponse>(
      `/sessions/${encodeURIComponent(sessionId)}/messages`,
      {
        method: "POST",
        body: JSON.stringify({ message, language: language || null }),
      }
    );
  },

  async sendVoiceTurn(
    sessionId: string,
    audioBlob: Blob,
    language?: string
  ): Promise<VoiceTurnResponse> {
    const form = new FormData();
    const mime = (audioBlob.type || "").toLowerCase();
    const ext = mime.includes("mp4")
      ? "m4a"
      : mime.includes("ogg")
      ? "ogg"
      : mime.includes("wav")
      ? "wav"
      : "webm";
    form.append("audio", audioBlob, `utterance.${ext}`);
    if (language) form.append("language", language);

    const res = await fetch(
      `${API_BASE}/sessions/${encodeURIComponent(sessionId)}/voice`,
      {
        method: "POST",
        credentials: "include",
        body: form,
      }
    );

    if (!res.ok) {
      let detail = `Voice request failed (${res.status})`;
      try {
        const data = (await res.json()) as { detail?: string };
        if (data.detail) detail = data.detail;
      } catch {
        // keep fallback
      }
      notifyIfUnauthorized(res.status, `/sessions/${sessionId}/voice`);
      throw new ApiError(res.status, detail);
    }
    return (await res.json()) as VoiceTurnResponse;
  },
};
