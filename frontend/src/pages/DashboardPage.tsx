import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Clock, MessageCircleHeart, PlusCircle } from "lucide-react";
import { apiClient, SessionInfo } from "../api/client";
import { useAuth } from "../context/AuthContext";

export function DashboardPage() {
  const { user } = useAuth();
  const [sessions, setSessions] = useState<SessionInfo[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    apiClient
      .listSessions()
      .then((data) => {
        if (active) setSessions(data);
      })
      .catch(() => {
        if (active) setError("Could not load sessions.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const activeSession = sessions.find((s) => s.active);

  return (
    <div className="space-y-8">
      <div className="rounded-3xl bg-white border border-[#E6E1D6] p-7 sm:p-9 flex flex-col sm:flex-row sm:items-center justify-between gap-6">
        <div className="space-y-1.5">
          <p className="text-xs uppercase tracking-wider text-[#6F5C7E] font-medium">
            Your Support Space
          </p>
          <h1 className="font-serif-display text-3xl text-[#242926]">
            Welcome{user?.email ? `, ${user.email}` : ""}
          </h1>
          <p className="text-sm text-[#5A635E]">
            Take things at your own pace. Start a new session or continue an active conversation.
          </p>
        </div>
        <Link
          to="/sessions/new"
          className="px-5 py-3 rounded-full bg-[#4F6F60] text-white hover:bg-[#3F5A4D] transition-colors text-sm font-medium inline-flex items-center gap-2 shrink-0 self-start sm:self-auto"
        >
          <PlusCircle className="w-4 h-4" />
          <span>New Support Session</span>
        </Link>
      </div>

      {error && (
        <div className="rounded-xl bg-[#FDF2F2] border border-[#F3D1D1] px-4 py-3 text-sm text-[#8F3535]">
          {error}
        </div>
      )}

      <div className="grid sm:grid-cols-2 gap-5">
        <div className="rounded-2xl bg-white border border-[#E6E1D6] p-6 space-y-3">
          <div className="flex items-center gap-2 text-[#4F6F60]">
            <MessageCircleHeart className="w-5 h-5" />
            <h2 className="font-medium text-[#242926]">Active Session</h2>
          </div>
          {loading ? (
            <p className="text-sm text-[#5A635E]">Loading...</p>
          ) : activeSession ? (
            <div className="space-y-3">
              <p className="text-sm text-[#5A635E]">
                Phase: <span className="text-[#242926] font-medium">{activeSession.journey_phase}</span>{" "}
                • Language: <span className="text-[#242926]">{activeSession.language}</span>
              </p>
              <Link
                to={`/sessions/${activeSession.session_id}`}
                className="inline-block px-4 py-2 rounded-full bg-[#E6EFEA] text-[#355245] text-sm font-medium hover:bg-[#D7E6DE]"
              >
                Continue Conversation
              </Link>
            </div>
          ) : (
            <p className="text-sm text-[#5A635E]">No active session right now.</p>
          )}
        </div>

        <div className="rounded-2xl bg-white border border-[#E6E1D6] p-6 space-y-3">
          <div className="flex items-center gap-2 text-[#6F5C7E]">
            <Clock className="w-5 h-5" />
            <h2 className="font-medium text-[#242926]">30-Minute Trial Status</h2>
          </div>
          {loading ? (
            <p className="text-sm text-[#5A635E]">Checking server timer...</p>
          ) : activeSession ? (
            <p className="text-sm text-[#5A635E]">
              Remaining in current session:{" "}
              <span className="font-semibold text-[#242926]">
                {Math.ceil(activeSession.trial_remaining_seconds / 60)} min
              </span>{" "}
              ({activeSession.trial_remaining_seconds}s)
            </p>
          ) : (
            <p className="text-sm text-[#5A635E]">
              Start a session to view your server-tracked 30-minute free trial timer.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
