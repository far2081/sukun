import React, { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Globe, HeartHandshake, LogOut, Menu, X } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { translations } from "../i18n/translations";

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, uiLang, setUiLang, logout } = useAuth();
  const t = translations[uiLang];
  const location = useLocation();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);

  const handleLogout = async () => {
    setMenuOpen(false);
    await logout();
    navigate("/");
  };

  const navLinkClass = (path: string) =>
    `text-sm px-3.5 py-2 rounded-full transition-all duration-200 min-h-[40px] inline-flex items-center ${
      location.pathname === path
        ? "bg-[#E8F0EC] text-[#1E352B] font-medium shadow-xs"
        : "text-[#51635A] hover:text-[#1E352B] hover:bg-[#F2ECE2]"
    }`;

  return (
    <div className="min-h-[100dvh] flex flex-col bg-[#FAF7F2] text-[#1E352B]">
      <header className="sticky top-0 z-30 bg-[#FAF7F2]/92 backdrop-blur-md border-b border-[#E7E0D4]">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-3">
          <Link
            to={user ? "/dashboard" : "/"}
            onClick={() => setMenuOpen(false)}
            className="flex items-center gap-2.5 shrink-0 group"
          >
            <span className="w-9 h-9 rounded-full bg-[#E8F0EC] text-[#1E352B] group-hover:bg-[#DCE8E2] transition-colors flex items-center justify-center">
              <HeartHandshake className="w-5 h-5" />
            </span>
            <span className="font-serif-display text-xl font-medium tracking-tight text-[#1E352B]">
              {t.brand}
            </span>
          </Link>

          {/* Desktop & Tablet Navigation */}
          <nav className="hidden md:flex items-center gap-1.5">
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
                  className="text-sm px-3.5 py-2 rounded-full text-[#5A635E] hover:text-[#242926] hover:bg-[#F2EFE8] inline-flex items-center gap-1.5 cursor-pointer"
                >
                  <LogOut className="w-4 h-4" />
                  <span>{t.nav.logout}</span>
                </button>
              </>
            ) : (
              <>
                <Link to="/login" className={navLinkClass("/login")}>
                  {t.nav.login}
                </Link>
                <Link
                  to="/register"
                  className="text-sm px-4 py-2 rounded-full bg-[#1E352B] text-[#FAF7F2] hover:bg-[#2C4B3D] transition-colors font-medium shadow-xs"
                >
                  {t.nav.register}
                </Link>
              </>
            )}

            <button
              type="button"
              onClick={() => setUiLang(uiLang === "en" ? "ur" : "en")}
              className="text-xs px-3 py-2 rounded-full border border-[#E6E1D6] bg-white text-[#5A635E] hover:text-[#242926] inline-flex items-center gap-1 cursor-pointer"
              aria-label="Toggle language"
            >
              <Globe className="w-3.5 h-3.5" />
              {uiLang === "en" ? "اردو" : "EN"}
            </button>
          </nav>

          {/* Mobile Controls */}
          <div className="flex md:hidden items-center gap-2">
            <button
              type="button"
              onClick={() => setUiLang(uiLang === "en" ? "ur" : "en")}
              className="text-xs px-3 min-h-[40px] rounded-full border border-[#E6E1D6] bg-white text-[#5A635E] inline-flex items-center gap-1 cursor-pointer"
              aria-label="Toggle language"
            >
              <Globe className="w-3.5 h-3.5" />
              {uiLang === "en" ? "اردو" : "EN"}
            </button>
            <button
              type="button"
              onClick={() => setMenuOpen((prev) => !prev)}
              className="w-10 h-10 rounded-full border border-[#E6E1D6] bg-white text-[#242926] inline-flex items-center justify-center cursor-pointer"
              aria-label="Toggle navigation menu"
            >
              {menuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {/* Mobile Drawer */}
        {menuOpen && (
          <nav className="md:hidden border-t border-[#E6E1D6] bg-[#FAF8F4] px-4 py-3 flex flex-col gap-1.5">
            {user ? (
              <>
                <Link
                  to="/dashboard"
                  onClick={() => setMenuOpen(false)}
                  className={navLinkClass("/dashboard")}
                >
                  {t.nav.dashboard}
                </Link>
                <Link
                  to="/sessions/new"
                  onClick={() => setMenuOpen(false)}
                  className={navLinkClass("/sessions/new")}
                >
                  {t.nav.newSession}
                </Link>
                <Link
                  to="/history"
                  onClick={() => setMenuOpen(false)}
                  className={navLinkClass("/history")}
                >
                  {t.nav.history}
                </Link>
                <Link
                  to="/settings"
                  onClick={() => setMenuOpen(false)}
                  className={navLinkClass("/settings")}
                >
                  {t.nav.settings}
                </Link>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="text-sm px-3.5 py-2.5 rounded-full text-[#8F3535] hover:bg-[#FDF2F2] inline-flex items-center gap-2 cursor-pointer text-start"
                >
                  <LogOut className="w-4 h-4" />
                  <span>{t.nav.logout}</span>
                </button>
              </>
            ) : (
              <>
                <Link
                  to="/login"
                  onClick={() => setMenuOpen(false)}
                  className={navLinkClass("/login")}
                >
                  {t.nav.login}
                </Link>
                <Link
                  to="/register"
                  onClick={() => setMenuOpen(false)}
                  className="text-sm px-4 py-2.5 rounded-full bg-[#4F6F60] text-white text-center font-medium"
                >
                  {t.nav.register}
                </Link>
              </>
            )}
          </nav>
        )}
      </header>

      <main className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 py-6 sm:py-10">
        {children}
      </main>

      <footer className="border-t border-[#E7E0D4] bg-[#F3EDE3] py-6 px-4 sm:px-6 text-xs text-[#51635A]">
        <div className="max-w-6xl mx-auto space-y-1.5">
          <p>{t.disclosure}</p>
          <p className="text-[#6F5C7E]">{t.crisisBanner}</p>
          <p className="pt-1 text-[#51635A]">
            Created by Farhana Aamir • Contact me:{" "}
            <a
              href="mailto:farzunmir@gmail.com"
              className="text-[#1E352B] font-medium underline hover:text-[#4F6F60]"
            >
              farzunmir@gmail.com
            </a>
          </p>
        </div>
      </footer>
    </div>
  );
}
