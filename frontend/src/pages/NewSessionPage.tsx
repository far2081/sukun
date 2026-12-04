import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { apiClient, ApiError } from "../api/client";

export function NewSessionPage() {
  const navigate = useNavigate();
  const [language, setLanguage] = useState("en");
  const [tone, setTone] = useState("warm");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const session = await apiClient.createSession({ language, tone, notes });
      navigate(`/sessions/${session.session_id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create session.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-xl mx-auto">
      <div className="rounded-3xl bg-white border border-[#E6E1D6] p-8 shadow-sm space-y-6">
        <div className="space-y-1.5">
          <h1 className="font-serif-display text-3xl text-[#242926]">
            Begin a Support Session
          </h1>
          <p className="text-sm text-[#5A635E]">
            Choose your preferred language and tone. Your 30-minute free trial timer is tracked on the server.
          </p>
        </div>

        {error && (
          <div className="rounded-xl bg-[#FDF2F2] border border-[#F3D1D1] px-4 py-3 text-sm text-[#8F3535]">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-5">
          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-[#242926]" htmlFor="sess-lang">
              Language
            </label>
            <select
              id="sess-lang"
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="w-full min-h-[44px] rounded-xl border border-[#E6E1D6] bg-[#FAF8F4] px-3.5 py-2.5 text-base sm:text-sm"
            >
              <option value="en">English</option>
              <option value="ur">Urdu (اردو)</option>
              <option value="ur-Latn">Roman Urdu</option>
              <option value="ur-en">Urdu-English Mixed</option>
            </select>
          </div>

          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-[#242926]" htmlFor="sess-tone">
              Conversation Tone
            </label>
            <select
              id="sess-tone"
              value={tone}
              onChange={(e) => setTone(e.target.value)}
              className="w-full min-h-[44px] rounded-xl border border-[#E6E1D6] bg-[#FAF8F4] px-3.5 py-2.5 text-base sm:text-sm"
            >
              <option value="warm">Warm &amp; Compassionate</option>
              <option value="gentle">Gentle &amp; Unhurried</option>
              <option value="calm">Calm &amp; Grounding</option>
            </select>
          </div>

          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-[#242926]" htmlFor="sess-notes">
              Optional Topic Note
            </label>
            <input
              id="sess-notes"
              type="text"
              maxLength={500}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="e.g., work stress, feeling overwhelmed"
              className="w-full min-h-[44px] rounded-xl border border-[#E6E1D6] bg-[#FAF8F4] px-3.5 py-2.5 text-base sm:text-sm"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full min-h-[48px] rounded-full bg-[#1E352B] text-[#FAF7F2] py-3 text-sm font-medium hover:bg-[#2C4B3D] disabled:opacity-60 transition-colors cursor-pointer"
          >
            {submitting ? "Starting session..." : "Start Session"}
          </button>
        </form>
      </div>
    </div>
  );
}
