import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { apiClient, ApiError } from "../api/client";
import { useAuth } from "../context/AuthContext";

export function RegisterPage() {
  const { setUser } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await apiClient.register(email, password);
      try {
        const verifiedUser = await apiClient.me();
        setUser(verifiedUser);
        navigate("/dashboard");
      } catch (meErr) {
        if (meErr instanceof ApiError && meErr.status === 401) {
          setError(
            "Account created, but session cookie could not be stored. Please ensure cookies are enabled and sign in."
          );
        } else {
          throw meErr;
        }
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to register right now.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-md mx-auto py-8">
      <div className="rounded-3xl bg-white border border-[#E6E1D6] p-8 shadow-sm space-y-6">
        <div className="space-y-1.5">
          <h1 className="font-serif-display text-3xl text-[#242926]">Create your space</h1>
          <p className="text-sm text-[#5A635E]">
            Start with a 30-minute free trial. Your sessions remain private to your account.
          </p>
        </div>

        {error && (
          <div className="rounded-xl bg-[#FDF2F2] border border-[#F3D1D1] px-4 py-3 text-sm text-[#8F3535]">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-[#242926]" htmlFor="reg-email">
              Email
            </label>
            <input
              id="reg-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full min-h-[44px] rounded-xl border border-[#E6E1D6] bg-[#FAF8F4] px-3.5 py-2.5 text-base sm:text-sm focus:outline-none focus:ring-2 focus:ring-[#4F6F60]/30"
              placeholder="you@example.com"
            />
          </div>

          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-[#242926]" htmlFor="reg-password">
              Password (minimum 8 characters)
            </label>
            <input
              id="reg-password"
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full min-h-[44px] rounded-xl border border-[#E6E1D6] bg-[#FAF8F4] px-3.5 py-2.5 text-base sm:text-sm focus:outline-none focus:ring-2 focus:ring-[#4F6F60]/30"
              placeholder="••••••••"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full min-h-[46px] rounded-full bg-[#1E352B] text-[#FAF7F2] py-2.5 text-sm font-medium hover:bg-[#2C4B3D] disabled:opacity-60 transition-colors cursor-pointer"
          >
            {submitting ? "Creating account..." : "Create Account"}
          </button>
        </form>

        <p className="text-xs text-center text-[#5A635E]">
          Already have an account?{" "}
          <Link to="/login" className="text-[#4F6F60] font-medium hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
