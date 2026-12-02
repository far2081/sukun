import { useNavigate } from "react-router-dom";
import { CreditCard, LogOut, Mic, Shield } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export function SettingsPage() {
  const { user, uiLang, setUiLang, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate("/");
  };

  return (
    <div className="max-w-2xl space-y-6">
      <h1 className="font-serif-display text-3xl text-[#242926]">Account &amp; Settings</h1>

      <div className="rounded-2xl bg-white border border-[#E6E1D6] p-6 space-y-3">
        <h2 className="font-medium text-[#242926]">Profile</h2>
        <p className="text-sm text-[#5A635E]">
          Email: <span className="text-[#242926] font-medium">{user?.email || "—"}</span>
        </p>
        <p className="text-xs text-[#5A635E]">Account ID: {user?.user_id}</p>
      </div>

      <div className="rounded-2xl bg-white border border-[#E6E1D6] p-6 space-y-3">
        <h2 className="font-medium text-[#242926]">Interface Language</h2>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => setUiLang("en")}
            className={`px-4 py-2 rounded-full text-sm cursor-pointer ${
              uiLang === "en"
                ? "bg-[#4F6F60] text-white"
                : "border border-[#E6E1D6] text-[#5A635E]"
            }`}
          >
            English (LTR)
          </button>
          <button
            type="button"
            onClick={() => setUiLang("ur")}
            className={`px-4 py-2 rounded-full text-sm cursor-pointer ${
              uiLang === "ur"
                ? "bg-[#4F6F60] text-white"
                : "border border-[#E6E1D6] text-[#5A635E]"
            }`}
          >
            اردو (RTL)
          </button>
        </div>
      </div>

      <div className="grid sm:grid-cols-2 gap-4">
        <div className="rounded-2xl bg-white border border-[#E6E1D6] p-5 space-y-1.5">
          <div className="flex items-center justify-between text-[#4F6F60]">
            <Mic className="w-4 h-4" />
            <span className="text-[11px] bg-[#E6EFEA] text-[#355245] px-2 py-0.5 rounded-full">
              Active
            </span>
          </div>
          <p className="text-sm font-medium text-[#242926]">Voice-to-Voice (STT → AI → TTS)</p>
          <p className="text-xs text-[#5A635E]">Turn-based speech routed through safety checks.</p>
        </div>

        <div className="rounded-2xl bg-[#F6F4FA] border border-[#E2DCEB] p-5 space-y-1.5">
          <div className="flex items-center justify-between text-[#6F5C7E]">
            <CreditCard className="w-4 h-4" />
            <span className="text-[11px] bg-white px-2 py-0.5 rounded-full">Coming Soon</span>
          </div>
          <p className="text-sm font-medium text-[#242926]">Plans &amp; Billing</p>
          <p className="text-xs text-[#5A635E]">30-minute free trial active.</p>
        </div>
      </div>

      <div className="rounded-2xl bg-[#E6EFEA]/60 border border-[#D4E2DA] p-5 flex items-start gap-3">
        <Shield className="w-5 h-5 text-[#355245] shrink-0 mt-0.5" />
        <p className="text-xs text-[#355245] leading-relaxed">
          Authentication uses HttpOnly cookies. Your conversations are never exposed to other users.
        </p>
      </div>

      <button
        type="button"
        onClick={handleLogout}
        className="px-5 py-2.5 rounded-full border border-[#E6E1D6] bg-white text-sm font-medium text-[#8F3535] hover:bg-[#FDF2F2] inline-flex items-center gap-2 cursor-pointer"
      >
        <LogOut className="w-4 h-4" />
        <span>Sign Out</span>
      </button>
    </div>
  );
}
