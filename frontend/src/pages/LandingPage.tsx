import { Link } from "react-router-dom";
import {
  ArrowRight,
  Clock,
  Compass,
  HeartHandshake,
  Leaf,
  Mic,
  ShieldCheck,
  Sparkles,
  Sun,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { translations } from "../i18n/translations";

export function LandingPage() {
  const { user, uiLang } = useAuth();
  const t = translations[uiLang].landing;

  const pillars = [
    {
      title: "Support",
      desc: "Attentive, non-judgmental listening that meets you where you are—never rushing into unsolicited advice.",
      icon: HeartHandshake,
      bg: "bg-[#E8F0EC]/75 border-[#D2E0D8]",
      iconColor: "text-[#1E352B]",
    },
    {
      title: "Healing",
      desc: "Gentle space to process grief, stress, anxiety, and emotional overwhelm at your own pace.",
      icon: Sparkles,
      bg: "bg-[#F3EFF7]/80 border-[#E1D8EB]",
      iconColor: "text-[#6F5C7E]",
    },
    {
      title: "Strength",
      desc: "Practical grounding, emotional regulation, and healthier thinking patterns when you feel ready.",
      icon: Leaf,
      bg: "bg-[#F9EDE4]/80 border-[#EED9C9]",
      iconColor: "text-[#8B5A3C]",
    },
    {
      title: "Independence",
      desc: "Designed to build your own clarity, confidence, and real-world support—never dependency.",
      icon: Sun,
      bg: "bg-[#F5F1E8] border-[#E5DEC9]",
      iconColor: "text-[#355245]",
    },
  ];

  const phases = [
    { step: "1", title: "Emotional Safety", desc: "Feel heard without judgment or pressure." },
    { step: "2", title: "Emotional Support", desc: "Gently ease emotional overload." },
    { step: "3", title: "Self-Understanding", desc: "Notice feelings, needs, and patterns." },
    { step: "4", title: "Mental Strength", desc: "Build grounding, boundaries, and coping skills." },
    { step: "5", title: "Independence", desc: "Strengthen your own choices and support." },
  ];

  return (
    <div className="space-y-12 sm:space-y-16 py-2 sm:py-4 animate-sukun-fade-up">
      {/* Editorial Split Hero */}
      <section className="rounded-3xl bg-[#FBF9F5] border border-[#E7E0D4] shadow-sm overflow-hidden">
        <div className="grid lg:grid-cols-12 items-center">
          <div className="lg:col-span-7 p-7 sm:p-11 lg:p-12 space-y-6">
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-[#F3EFF7] border border-[#E2D9EC] text-[#6F5C7E] text-xs font-medium">
              <Sparkles className="w-3.5 h-3.5" />
              <span>English • اردو • Roman Urdu • Mixed Speech</span>
            </div>

            <h1 className="font-serif-display text-4xl sm:text-5xl lg:text-[3.25rem] leading-[1.12] tracking-tight text-[#1E352B]">
              {uiLang === "en" ? "A Safe Space to Be Heard." : t.heroTitle}
            </h1>

            <p className="text-base sm:text-lg text-[#4B5D54] leading-relaxed max-w-xl">
              {t.heroSubtitle}
            </p>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <Link
                to={user ? "/sessions/new" : "/register"}
                className="min-h-[48px] px-7 py-3 rounded-full bg-[#1E352B] text-[#FAF7F2] hover:bg-[#2C4B3D] transition-all font-medium inline-flex items-center gap-2 shadow-sm"
              >
                <span>Start Your Session</span>
                <ArrowRight className="w-4 h-4" />
              </Link>
              {!user && (
                <Link
                  to="/login"
                  className="min-h-[48px] px-6 py-3 rounded-full border border-[#DFD7C8] bg-[#FAF7F2] text-[#1E352B] hover:bg-[#EFE9DE] transition-colors font-medium inline-flex items-center"
                >
                  {t.signIn}
                </Link>
              )}
            </div>
          </div>

          <div className="lg:col-span-5 h-64 sm:h-80 lg:h-full min-h-[280px] bg-[#F5EAE0] relative overflow-hidden">
            <img
              src="/hero-wellness.jpg"
              alt="Calm botanical illustration representing emotional wellness and connection"
              className="w-full h-full object-cover object-center"
            />
          </div>
        </div>
      </section>

      {/* Support -> Healing -> Strength -> Independence */}
      <section className="space-y-6">
        <div className="space-y-1.5">
          <p className="text-xs uppercase tracking-[0.14em] text-[#6F5C7E] font-medium">
            Our Guiding Philosophy
          </p>
          <h2 className="font-serif-display text-2xl sm:text-3xl text-[#1E352B]">
            Support, Healing, Strength &amp; Independence
          </h2>
        </div>

        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {pillars.map((pillar) => {
            const Icon = pillar.icon;
            return (
              <div
                key={pillar.title}
                className={`rounded-2xl border p-6 space-y-3 transition-transform duration-200 hover:-translate-y-0.5 ${pillar.bg}`}
              >
                <span className={`inline-flex w-10 h-10 rounded-full bg-white/80 items-center justify-center ${pillar.iconColor}`}>
                  <Icon className="w-5 h-5" />
                </span>
                <h3 className="font-serif-display text-xl text-[#1E352B]">{pillar.title}</h3>
                <p className="text-sm text-[#4B5D54] leading-relaxed">{pillar.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* 5-Stage Adaptive Healing Journey */}
      <section className="rounded-3xl bg-[#F5F1E9] border border-[#E7E0D4] p-6 sm:p-8 space-y-5">
        <div className="flex items-center gap-2.5 text-[#1E352B]">
          <Compass className="w-5 h-5 text-[#4F6F60]" />
          <h2 className="font-serif-display text-2xl">{t.journeyTitle}</h2>
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3.5">
          {phases.map((p) => (
            <div
              key={p.step}
              className="rounded-2xl bg-[#FAF7F2] border border-[#E7E0D4] p-4 space-y-2"
            >
              <span className="inline-flex w-7 h-7 rounded-full bg-[#E8F0EC] text-[#1E352B] text-xs font-semibold items-center justify-center">
                {p.step}
              </span>
              <h3 className="font-medium text-sm text-[#1E352B]">{p.title}</h3>
              <p className="text-xs text-[#51635A] leading-relaxed">{p.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Core Capabilities */}
      <section className="grid md:grid-cols-3 gap-4">
        <div className="rounded-2xl bg-[#FBF9F5] border border-[#E7E0D4] p-6 space-y-2.5 shadow-2xs">
          <Clock className="w-5 h-5 text-[#4F6F60]" />
          <h3 className="font-medium text-[#1E352B]">30-Minute Server-Tracked Trial</h3>
          <p className="text-sm text-[#51635A] leading-relaxed">
            Your trial time is tracked transparently on the server across sessions.
          </p>
        </div>

        <div className="rounded-2xl bg-[#FBF9F5] border border-[#E7E0D4] p-6 space-y-2.5 shadow-2xs">
          <div className="flex items-center justify-between">
            <Mic className="w-5 h-5 text-[#4F6F60]" />
            <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-[#E8F0EC] text-[#1E352B] font-medium">
              Available
            </span>
          </div>
          <h3 className="font-medium text-[#1E352B]">Turn-Based Voice-to-Voice</h3>
          <p className="text-sm text-[#51635A] leading-relaxed">
            Speak naturally in English or Urdu through our safety-first STT → AI → TTS pipeline.
          </p>
        </div>

        <div className="rounded-2xl bg-[#F3EFF7]/75 border border-[#E2D9EC] p-6 space-y-2.5 shadow-2xs">
          <div className="flex items-center justify-between">
            <ShieldCheck className="w-5 h-5 text-[#6F5C7E]" />
            <span className="text-[11px] px-2.5 py-0.5 rounded-full bg-white text-[#6F5C7E] font-medium">
              Safety First
            </span>
          </div>
          <h3 className="font-medium text-[#1E352B]">Private &amp; Responsible</h3>
          <p className="text-sm text-[#51635A] leading-relaxed">
            HttpOnly session protection, deterministic crisis routing, and clear non-clinical boundaries.
          </p>
        </div>
      </section>

      {/* Safety & Crisis Notice */}
      <section className="rounded-2xl bg-[#E8F0EC]/70 border border-[#D2E0D8] p-6 flex items-start gap-3">
        <ShieldCheck className="w-5 h-5 text-[#1E352B] shrink-0 mt-0.5" />
        <p className="text-sm text-[#1E352B] leading-relaxed">
          {translations[uiLang].disclosure} {translations[uiLang].crisisBanner}
        </p>
      </section>
    </div>
  );
}
