import { Link } from "react-router-dom";
import { ArrowRight, Clock, CreditCard, Mic, ShieldCheck, Sparkles } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { translations } from "../i18n/translations";

export function LandingPage() {
  const { user, uiLang } = useAuth();
  const t = translations[uiLang].landing;

  const phases = [
    { step: "1", title: "Emotional Safety", desc: "Feel heard without judgment or rushing." },
    { step: "2", title: "Emotional Support", desc: "Gently ease emotional overload." },
    { step: "3", title: "Self-Understanding", desc: "Notice feelings, needs, and patterns." },
    { step: "4", title: "Mental Strength", desc: "Build grounding, boundaries, and coping skills." },
    { step: "5", title: "Independence", desc: "Strengthen your own choices and real-world support." },
  ];

  return (
    <div className="space-y-12 py-4">
      <section className="rounded-3xl bg-white border border-[#E6E1D6] p-8 sm:p-12 shadow-sm">
        <div className="max-w-2xl space-y-6">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#F1EEF7] text-[#6F5C7E] text-xs font-medium">
            <Sparkles className="w-3.5 h-3.5" />
            <span>English • اردو • Roman Urdu • Mixed Speech</span>
          </div>
          <h1 className="font-serif-display text-3xl sm:text-5xl leading-tight text-[#242926]">
            {t.heroTitle}
          </h1>
          <p className="text-base sm:text-lg text-[#5A635E] leading-relaxed">
            {t.heroSubtitle}
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Link
              to={user ? "/sessions/new" : "/register"}
              className="px-6 py-3 rounded-full bg-[#4F6F60] text-white hover:bg-[#3F5A4D] transition-colors font-medium inline-flex items-center gap-2"
            >
              <span>{t.startTrial}</span>
              <ArrowRight className="w-4 h-4" />
            </Link>
            {!user && (
              <Link
                to="/login"
                className="px-6 py-3 rounded-full border border-[#E6E1D6] bg-[#FAF8F4] text-[#242926] hover:bg-[#F2EFE8] transition-colors font-medium"
              >
                {t.signIn}
              </Link>
            )}
          </div>
        </div>
      </section>

      <section className="space-y-5">
        <h2 className="font-serif-display text-2xl text-[#242926]">{t.journeyTitle}</h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-4">
          {phases.map((p) => (
            <div
              key={p.step}
              className="rounded-2xl bg-white border border-[#E6E1D6] p-5 space-y-2"
            >
              <span className="inline-flex w-7 h-7 rounded-full bg-[#E6EFEA] text-[#355245] text-xs font-semibold items-center justify-center">
                {p.step}
              </span>
              <h3 className="font-medium text-sm text-[#242926]">{p.title}</h3>
              <p className="text-xs text-[#5A635E] leading-relaxed">{p.desc}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="grid md:grid-cols-3 gap-4">
        <div className="rounded-2xl bg-white border border-[#E6E1D6] p-6 space-y-2">
          <Clock className="w-5 h-5 text-[#4F6F60]" />
          <h3 className="font-medium text-[#242926]">30-Minute Server-Tracked Trial</h3>
          <p className="text-sm text-[#5A635E]">
            Your trial time is tracked transparently on the server across sessions.
          </p>
        </div>

        <div className="rounded-2xl bg-white border border-[#E6E1D6] p-6 space-y-2">
          <div className="flex items-center justify-between">
            <Mic className="w-5 h-5 text-[#4F6F60]" />
            <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-[#E6EFEA] text-[#355245] font-medium">
              Available
            </span>
          </div>
          <h3 className="font-medium text-[#242926]">Turn-Based Voice-to-Voice</h3>
          <p className="text-sm text-[#5A635E]">
            Speak naturally in English or Urdu through our safety-first STT → AI → TTS pipeline.
          </p>
        </div>

        <div className="rounded-2xl bg-[#F6F4FA] border border-[#E2DCEB] p-6 space-y-2">
          <div className="flex items-center justify-between">
            <CreditCard className="w-5 h-5 text-[#6F5C7E]" />
            <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-white text-[#6F5C7E] font-medium">
              Coming Soon
            </span>
          </div>
          <h3 className="font-medium text-[#242926]">{t.comingSoonBilling}</h3>
          <p className="text-sm text-[#5A635E]">{t.comingSoonBillingDesc}</p>
        </div>
      </section>

      <section className="rounded-2xl bg-[#E6EFEA]/60 border border-[#D4E2DA] p-6 flex items-start gap-3">
        <ShieldCheck className="w-5 h-5 text-[#355245] shrink-0 mt-0.5" />
        <p className="text-sm text-[#355245] leading-relaxed">
          {translations[uiLang].disclosure} {translations[uiLang].crisisBanner}
        </p>
      </section>
    </div>
  );
}
