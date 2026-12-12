"use client";

import { useEffect, useState } from "react";
import { api, type GoogleStart } from "@/lib/api";
import { ErrorNotice, errorMessage } from "./ui";

/** The server returns only a code, so nothing from the address bar is ever shown as text. */
const PROBLEMS = new Map([
  ["cancelled", "You closed Google’s page before finishing. Try again, or use your password."],
  ["expired", "That took too long, or was started in another window. Try again."],
  ["unavailable", "Google isn’t responding. Try again in a moment, or use your password."],
  ["no_account", "That Google account doesn’t have access here. Check that you picked your work account, or ask HR to invite you."],
  ["wrong_account", "That isn’t the Google account HR has for you. Pick your work account, or ask HR for help."],
  ["link_needed", "Google can’t confirm that address is still yours. Open your personal link from HR and continue with Google there, or use your password."],
  ["unverified_email", "Google hasn’t confirmed that account’s email address. Confirm it with Google first."],
  ["link_invalid", "This link has expired or was already used. Ask HR for a new one."],
  ["already_set_up", "This workspace is already set up. Sign in instead."],
  ["not_set_up", "This workspace isn’t set up yet."],
  ["wrong_setup_code", "That setup code is not right."],
  ["too_many_attempts", "Too many wrong codes. Try again in 15 minutes."],
]);

function takeProblem() {
  const code = new URLSearchParams(window.location.search).get("google");
  return code ? (PROBLEMS.get(code) ?? "Something went wrong with Google. Try again, or use your password.") : null;
}

/** "Continue with Google" above a password form, and whatever went wrong on the way back. */
export function GoogleSignIn({ enabled, ...start }: GoogleStart & { enabled: boolean }) {
  const [problem, setProblem] = useState<string | null>(takeProblem);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    // Shown once: a reload or a bookmark should not repeat it.
    if (window.location.search) window.history.replaceState(null, "", window.location.pathname + window.location.hash);
    // The browser's Back button can bring this page back exactly as it was left.
    const onShow = () => setBusy(false);
    window.addEventListener("pageshow", onShow);
    return () => window.removeEventListener("pageshow", onShow);
  }, []);

  const go = async () => {
    setBusy(true);
    setProblem(null);
    try {
      window.location.assign((await api.startGoogle(start)).url);
    } catch (err) {
      setProblem(errorMessage(err));
      setBusy(false);
    }
  };

  const notice = problem ? <ErrorNotice title="Not signed in with Google" message={problem} /> : null;
  if (!enabled) return notice;
  return (
    <div className="space-y-5">
      {notice}
      {/* Google's rules fix the logo, colours and wording, in both of our themes. */}
      <button
        type="button"
        onClick={go}
        disabled={busy}
        aria-busy={busy || undefined}
        className="flex min-h-11 w-full items-center justify-center gap-2.5 rounded-sm border border-[#747775] bg-white px-3 text-base font-medium text-[#1f1f1f] transition hover:bg-[#f2f2f2] disabled:opacity-60"
        style={{ fontFamily: '"Google Sans", Roboto, var(--font-sans)' }}
      >
        <svg aria-hidden width="20" height="20" viewBox="0 0 48 48">
          <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z" />
          <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z" />
          <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z" />
          <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z" />
        </svg>
        Continue with Google
      </button>
      <p className="flex items-center gap-3 text-sm text-muted before:h-px before:flex-1 before:bg-line-strong after:h-px after:flex-1 after:bg-line-strong">or</p>
    </div>
  );
}
