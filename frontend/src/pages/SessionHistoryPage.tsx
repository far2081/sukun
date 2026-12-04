import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiClient, ApiError, SessionInfo } from "../api/client";

export function SessionHistoryPage() {
  const [sessions, setSessions] = useState<SessionInfo[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiClient
      .listSessions()
      .then(setSessions)
      .catch((err) =>
        setError(err instanceof ApiError ? err.message : "Could not load session history.")
      )
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6 animate-sukun-fade-up">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="font-serif-display text-3xl text-[#1E352B]">Session History</h1>
        <Link
          to="/sessions/new"
          className="min-h-[42px] px-5 py-2 rounded-full bg-[#1E352B] text-[#FAF7F2] text-sm font-medium hover:bg-[#2C4B3D] inline-flex items-center transition-colors"
        >
          New Session
        </Link>
      </div>

      {error && (
        <div className="rounded-xl bg-[#FDF2F2] border border-[#F3D1D1] px-4 py-3 text-sm text-[#8F3535]">
          {error}
        </div>
      )}

      {loading ? (
        <p className="text-sm text-[#5A635E]">Loading sessions...</p>
      ) : sessions.length === 0 ? (
        <div className="rounded-2xl bg-white border border-[#E6E1D6] p-8 text-center text-sm text-[#5A635E]">
          You have not started any support sessions yet.
        </div>
      ) : (
        <div className="space-y-3">
          {sessions.map((s) => (
            <Link
              key={s.session_id}
              to={`/sessions/${s.session_id}`}
              className="block rounded-2xl bg-white border border-[#E6E1D6] p-5 hover:border-[#4F6F60]/50 transition-colors"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="space-y-1">
                  <p className="text-sm font-medium text-[#242926]">
                    {s.journey_phase} • {s.language}
                  </p>
                  <p className="text-xs text-[#5A635E]">
                    Duration: {s.duration_seconds}s • Trial remaining:{" "}
                    {Math.ceil(s.trial_remaining_seconds / 60)} min
                  </p>
                </div>
                <span
                  className={`text-xs px-3 py-1 rounded-full font-medium ${
                    s.active
                      ? "bg-[#E6EFEA] text-[#355245]"
                      : "bg-[#F2EFE8] text-[#5A635E]"
                  }`}
                >
                  {s.status}
                </span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
