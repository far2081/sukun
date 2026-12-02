import React from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Globe, HeartHandshake, LogOut } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { translations } from "../i18n/translations";

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, uiLang, setUiLang, logout } = useAuth();
  const t = translations[uiLang];
  const location = useLocation();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate("/");
  };

  const navLinkClass = (path: string) =>
    `text-sm px-3 py-1.5 rounded-full transition-colors ${
      location.pathname === path
        ? "bg-[#E6EFEA] text-[#355245] font-medium"
        : "text-[#5A635E] hover:text-[#242926] hover:bg-[#F2EFE8]"
    }`;

  return (
    <div className="min-h-screen flex flex-col bg-[#FAF8F4] text-[#242926]">
      <header className="sticky top-0 z-20 bg-[#FAF8F4]/90 backdrop-blur border-b border-[#E6E1D6]">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <Link to={user ? "/dashboard" : "/"} className="flex items-center gap-2.5">
            <span className="w-9 h-9 rounded-full bg-[#E6EFEA] text-[#4F6F60] flex items-center justify-center">
              <HeartHandshake className="w-5 h-5" />
            </span>
            <span className="font-serif-display text-xl font-medium tracking-tight">
              {t.brand}
            </span>
          </Link>

          <nav className="flex items-center gap-1 sm:gap-2 flex-wrap">
            {user ? (
              <>
                <Link to="/dashboard" className={navLinkClass("/dashboard")}>
                  {t.nav.dashboard}
                </Link>
                <Link to="/sessions/new" className={navLinkClass("/sessions/new")}>
                  {t.nav.newSession}
                </Link>
                <Link to="/history" className={navLinkClass("/history")}>
                  {t.nav.history}
                </Link>
                <Link to="/settings" className={navLinkClass("/settings")}>
                  {t.nav.settings}
                </Link>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="text-sm px-3 py-1.5 rounded-full text-[#5A635E] hover:text-[#242926] hover:bg-[#F2EFE8] inline-flex items-center gap-1.5 cursor-pointer"
                >
                  <LogOut className="w-4 h-4" />
                  <span className="hidden sm:inline">{t.nav.logout}</span>
                </button>
              </>
            ) : (
              <>
                <Link to="/login" className={navLinkClass("/login")}>
                  {t.nav.login}
                </Link>
                <Link
                  to="/register"
                  className="text-sm px-4 py-1.5 rounded-full bg-[#4F6F60] text-white hover:bg-[#3F5A4D] transition-colors font-medium"
                >
                  {t.nav.register}
                </Link>
              </>
            )}

            <button
              type="button"
              onClick={() => setUiLang(uiLang === "en" ? "ur" : "en")}
              className="text-xs px-2.5 py-1.5 rounded-full border border-[#E6E1D6] bg-white text-[#5A635E] hover:text-[#242926] inline-flex items-center gap-1 cursor-pointer"
              aria-label="Toggle language"
            >
              <Globe className="w-3.5 h-3.5" />
              {uiLang === "en" ? "اردو" : "EN"}
            </button>
          </nav>
        </div>
      </header>

      <main className="flex-1 max-w-5xl w-full mx-auto px-4 sm:px-6 py-8">
        {children}
      </main>

      <footer className="border-t border-[#E6E1D6] bg-[#F5F2EB] py-5 px-4 sm:px-6 text-xs text-[#5A635E]">
        <div className="max-w-5xl mx-auto space-y-1.5">
          <p>{t.disclosure}</p>
          <p className="text-[#6F5C7E]">{t.crisisBanner}</p>
        </div>
      </footer>
    </div>
  );
}
