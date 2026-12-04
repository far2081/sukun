import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Compass,
  History,
  MessageCircleHeart,
  PlusCircle,
  SlidersHorizontal,
} from "lucide-react";
import { apiClient, SessionInfo } from "../api/client";
import { useAuth } from "../context/AuthContext";

const JOURNEY_STEPS = [
  "Emotional Safety",
  "Emotional Support",
  "Self-Understanding",
  "Mental Strength",
  "Independence",
];

export function DashboardPage() {
  const { user, uiLang } = useAuth();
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
  const latestSession = activeSession ?? sessions[0];
  const currentPhase = latestSession?.journey_phase ?? "Emotional Safety";
  const currentStepIdx = Math.max(0, JOURNEY_STEPS.indexOf(currentPhase));

  return (
    <div className="space-y-6 sm:space-y-8 animate-sukun-fade-up">
      {/* Welcome Banner */}
      <div className="rounded-3xl bg-[#FBF9F5] border border-[#E7E0D4] p-6 sm:p-9 flex flex-col sm:flex-row sm:items-center justify-between gap-5 shadow-xs">
        <div className="space-y-1.5">
          <p className="text-xs uppercase tracking-[0.14em] text-[#6F5C7E] font-medium">
            Your Support Space
          </p>
          <h1 className="font-serif-display text-3xl sm:text-4xl text-[#1E352B]">
            Welcome{user?.email ? `, ${user.email}` : ""}
          </h1>
          <p className="text-sm text-[#51635A] max-w-xl">
            Take things at your own pace. Start a new conversation, return to an earlier session, or
            adjust your personal preferences.
          </p>
        </div>
        <Link
          to="/sessions/new"
          className="min-h-[46px] px-6 py-3 rounded-full bg-[#1E352B] text-[#FAF7F2] hover:bg-[#2C4B3D] transition-colors text-sm font-medium inline-flex items-center justify-center gap-2 shrink-0 self-start sm:self-auto shadow-xs"
        >
          <PlusCircle className="w-4 h-4" />
          <span>Start a New Session</span>
        </Link>
      </div>

      {error && (
        <div className="rounded-xl bg-[#FDF2F2] border border-[#F3D1D1] px-4 py-3 text-sm text-[#8F3535]">
          {error}
        </div>
      )}

      {/* Primary Action Cards: Start New + Continue Previous */}
      <div className="grid md:grid-cols-2 gap-5">
        <Link
          to="/sessions/new"
          className="group rounded-3xl bg-[#E8F0EC]/75 border border-[#D2E0D8] p-6 sm:p-7 space-y-3 hover:border-[#4F6F60] transition-all"
        >
          <div className="flex items-center justify-between">
            <span className="w-10 h-10 rounded-full bg-white text-[#1E352B] flex items-center justify-center shadow-2xs">
              <PlusCircle className="w-5 h-5" />
            </span>
            <ArrowRight className="w-4 h-4 text-[#1E352B] group-hover:translate-x-0.5 transition-transform" />
          </div>
          <h2 className="font-serif-display text-2xl text-[#1E352B]">Start a New Session</h2>
          <p className="text-sm text-[#4B5D54] leading-relaxed">
            Choose your preferred language and tone for a calm text or voice conversation.
          </p>
        </Link>

        <div className="rounded-3xl bg-[#FBF9F5] border border-[#E7E0D4] p-6 sm:p-7 space-y-3">
          <div className="flex items-center justify-between">
            <span className="w-10 h-10 rounded-full bg-[#F9EDE4] text-[#8B5A3C] flex items-center justify-center">
              <MessageCircleHeart className="w-5 h-5" />
            </span>
            {latestSession && (
              <span
                className={`text-[11px] px-2.5 py-0.5 rounded-full font-medium ${
                  latestSession.active
                    ? "bg-[#E8F0EC] text-[#1E352B]"
                    : "bg-[#F2ECE2] text-[#51635A]"
                }`}
              >
                {latestSession.active ? "Active" : latestSession.status}
              </span>
            )}
          </div>
          <h2 className="font-serif-display text-2xl text-[#1E352B]">
            Continue Previous Session
          </h2>
          {loading ? (
            <p className="text-sm text-[#51635A]">Loading sessions...</p>
          ) : latestSession ? (
            <div className="space-y-3">
              <p className="text-sm text-[#51635A]">
                Phase: <span className="text-[#1E352B] font-medium">{latestSession.journey_phase}</span>{" "}
                • Language: <span className="text-[#1E352B]">{latestSession.language}</span> •{" "}
                {Math.ceil(latestSession.trial_remaining_seconds / 60)} min remaining
              </p>
              <Link
                to={`/sessions/${latestSession.session_id}`}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full bg-[#1E352B] text-[#FAF7F2] text-sm font-medium hover:bg-[#2C4B3D] transition-colors"
              >
                <span>{latestSession.active ? "Continue Conversation" : "View Session"}</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          ) : (
            <p className="text-sm text-[#51635A]">
              No previous session yet. When you start one, you can return to it anytime here.
            </p>
          )}
        </div>
      </div>

      {/* Healing Journey Card */}
      <div className="rounded-3xl bg-[#F5F1E9] border border-[#E7E0D4] p-6 sm:p-7 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <Compass className="w-5 h-5 text-[#4F6F60]" />
            <h2 className="font-serif-display text-2xl text-[#1E352B]">Healing Journey</h2>
          </div>
          <span className="text-xs px-3 py-1 rounded-full bg-[#FAF7F2] border border-[#E7E0D4] text-[#1E352B] font-medium">
            Current focus: {currentPhase}
          </span>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
          {JOURNEY_STEPS.map((step, idx) => {
            const isCurrent = idx === currentStepIdx;
            return (
              <div
                key={step}
                className={`rounded-2xl p-3.5 border text-xs transition-colors ${
                  isCurrent
                    ? "bg-[#E8F0EC] border-[#4F6F60]/40 text-[#1E352B] font-medium"
                    : "bg-[#FAF7F2] border-[#E7E0D4] text-[#51635A]"
                }`}
              >
                <span className="block text-[11px] opacity-75 mb-1">Stage {idx + 1}</span>
                <span>{step}</span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Secondary Cards: Session History + Personal Preferences */}
      <div className="grid md:grid-cols-2 gap-5">
        <Link
          to="/history"
          className="group rounded-2xl bg-[#FBF9F5] border border-[#E7E0D4] p-6 flex items-center justify-between gap-4 hover:border-[#4F6F60]/60 transition-colors"
        >
          <div className="flex items-start gap-3.5">
            <span className="w-10 h-10 rounded-full bg-[#F3EFF7] text-[#6F5C7E] flex items-center justify-center shrink-0">
              <History className="w-5 h-5" />
            </span>
            <div className="space-y-1">
              <h3 className="font-medium text-[#1E352B]">Session History</h3>
              <p className="text-xs text-[#51635A]">
                {sessions.length === 0
                  ? "No past sessions recorded yet."
                  : `${sessions.length} support ${sessions.length === 1 ? "session" : "sessions"} saved privately to your account.`}
              </p>
            </div>
          </div>
          <ArrowRight className="w-4 h-4 text-[#51635A] group-hover:translate-x-0.5 transition-transform shrink-0" />
        </Link>

        <Link
          to="/settings"
          className="group rounded-2xl bg-[#FBF9F5] border border-[#E7E0D4] p-6 flex items-center justify-between gap-4 hover:border-[#4F6F60]/60 transition-colors"
        >
          <div className="flex items-start gap-3.5">
            <span className="w-10 h-10 rounded-full bg-[#E8F0EC] text-[#1E352B] flex items-center justify-center shrink-0">
              <SlidersHorizontal className="w-5 h-5" />
            </span>
            <div className="space-y-1">
              <h3 className="font-medium text-[#1E352B]">Personal Preferences</h3>
              <p className="text-xs text-[#51635A]">
                Interface: {uiLang === "ur" ? "Urdu (RTL)" : "English (LTR)"} • Voice &amp; account
                privacy settings.
              </p>
            </div>
          </div>
          <ArrowRight className="w-4 h-4 text-[#51635A] group-hover:translate-x-0.5 transition-transform shrink-0" />
        </Link>
      </div>
    </div>
  );
}
