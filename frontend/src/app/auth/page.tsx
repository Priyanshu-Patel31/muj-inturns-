"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { GraduationCap, Building2, Eye, EyeOff, AlertTriangle, Loader2 } from "lucide-react";
import { useAuth } from "@/lib/auth/AuthContext";
import { ApiError } from "@/lib/api/client";
import type { User } from "@/lib/api/types";

type Who = "student" | "company";
type Mode = "signin" | "register";

const MIN_PASSWORD = 10; // must match the backend rule

const home = (user: User) => (user.role === "company" ? "/recruiter" : "/internships");

export default function AuthPage() {
  const router = useRouter();
  const { state, login, registerStudent, registerCompany } = useAuth();

  const [who, setWho] = useState<Who>("student");
  const [mode, setMode] = useState<Mode>("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState(""); // full name (student) or company name
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ message: string; requestId: string | null } | null>(null);

  // Already signed in: this page has nothing to offer.
  useEffect(() => {
    if (state.status === "authenticated") router.replace(home(state.user));
  }, [state, router]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    setError(null);
    if (mode === "register" && password.length < MIN_PASSWORD) {
      setError({ message: `Password must be at least ${MIN_PASSWORD} characters.`, requestId: null });
      return;
    }
    setBusy(true);
    try {
      const user =
        mode === "signin"
          ? await login(email.trim(), password)
          : who === "student"
            ? await registerStudent(email.trim(), password, name.trim())
            : await registerCompany(email.trim(), password, name.trim());
      router.push(home(user));
    } catch (err) {
      if (err instanceof ApiError) setError({ message: err.message, requestId: err.requestId });
      else setError({ message: "Something went wrong. Please try again.", requestId: null });
      setBusy(false);
    }
  };

  const tab = (active: boolean) =>
    `py-2.5 px-3 rounded-lg text-sm text-center transition-all font-semibold flex items-center justify-center gap-2 ${
      active ? "bg-white text-[#2A2421] shadow-xs" : "text-[#605850] hover:text-[#2A2421]"
    }`;
  const input =
    "w-full rounded-xl border border-[#d8d0c8] bg-white px-3.5 py-2.5 text-sm text-[#2A2421] focus:outline-none focus:ring-2 focus:ring-[#c2652a]/40 focus:border-[#c2652a]";

  return (
    <div className="w-full min-h-[calc(100vh-120px)] flex items-start justify-center px-4 py-10">
      <div className="w-full max-w-md bg-white p-6 sm:p-8 rounded-2xl border border-[#d8d0c8]/70 shadow-sm space-y-5">
        <div>
          <h1 className="text-2xl font-bold font-headline text-[#2A2421]">
            {mode === "signin" ? "Sign in" : "Create an account"}
          </h1>
          <p className="text-sm text-[#605850] mt-1">
            {mode === "signin"
              ? "Use the email and password you registered with."
              : "This is a project prototype: use a password you do not use anywhere else."}
          </p>
        </div>

        {mode === "register" && (
          <div className="grid grid-cols-2 p-1 bg-[#f2ece4] rounded-xl gap-1 border border-[#d8d0c8]/60" role="tablist" aria-label="Account type">
            <button type="button" role="tab" aria-selected={who === "student"} onClick={() => setWho("student")} className={tab(who === "student")}>
              <GraduationCap className="w-4 h-4 text-[#c2652a]" aria-hidden /> Student
            </button>
            <button type="button" role="tab" aria-selected={who === "company"} onClick={() => setWho("company")} className={tab(who === "company")}>
              <Building2 className="w-4 h-4 text-[#c2652a]" aria-hidden /> Company
            </button>
          </div>
        )}

        <form onSubmit={submit} className="space-y-4" noValidate>
          {mode === "register" && (
            <div>
              <label htmlFor="name" className="block text-xs font-semibold text-[#605850] mb-1">
                {who === "student" ? "Full name" : "Company name"}
              </label>
              <input id="name" className={input} value={name} onChange={(e) => setName(e.target.value)} required maxLength={120} autoComplete={who === "student" ? "name" : "organization"} />
            </div>
          )}
          <div>
            <label htmlFor="email" className="block text-xs font-semibold text-[#605850] mb-1">Email</label>
            <input id="email" type="email" className={input} value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
          </div>
          <div>
            <label htmlFor="password" className="block text-xs font-semibold text-[#605850] mb-1">
              Password{mode === "register" && ` (at least ${MIN_PASSWORD} characters)`}
            </label>
            <div className="relative">
              <input
                id="password"
                type={showPassword ? "text" : "password"}
                className={`${input} pr-10`}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                autoComplete={mode === "signin" ? "current-password" : "new-password"}
              />
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                className="absolute inset-y-0 right-0 px-3 text-[#605850]"
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
          </div>

          {error && (
            <div role="alert" className="flex gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800">
              <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" aria-hidden />
              <div>
                <p>{error.message}</p>
                {error.requestId && <p className="text-[11px] text-red-700/80 mt-1">Reference: {error.requestId}</p>}
              </div>
            </div>
          )}

          <button
            type="submit"
            disabled={busy || state.status === "loading"}
            className="w-full px-5 py-3 rounded-xl bg-[#c2652a] hover:bg-[#b05721] disabled:opacity-60 text-white font-bold text-sm shadow-md flex items-center justify-center gap-2"
          >
            {busy && <Loader2 className="w-4 h-4 animate-spin" aria-hidden />}
            {mode === "signin" ? "Sign in" : "Create account"}
          </button>
        </form>

        <p className="text-sm text-[#605850] text-center">
          {mode === "signin" ? "New here? " : "Already registered? "}
          <button
            type="button"
            className="font-semibold text-[#c2652a] hover:underline"
            onClick={() => {
              setMode(mode === "signin" ? "register" : "signin");
              setError(null);
            }}
          >
            {mode === "signin" ? "Create an account" : "Sign in"}
          </button>
        </p>
        <p className="text-[11px] text-[#9a9088] text-center">
          Company accounts are not verified in this prototype. Password reset and single sign-on are not built.
        </p>
      </div>
    </div>
  );
}
