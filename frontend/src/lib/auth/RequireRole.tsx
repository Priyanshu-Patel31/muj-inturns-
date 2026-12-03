"use client";

import { useEffect, type ReactNode } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";
import { useAuth } from "./AuthContext";

/**
 * Shows its children only to a signed-in user with the given role.
 * This is a convenience for the person using the site, NOT security: every API call is checked
 * again by the backend, which is what actually keeps data safe.
 */
export function RequireRole({ role, children }: { role: "student" | "company"; children: ReactNode }) {
  const { state } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (state.status === "anonymous") router.replace("/auth");
  }, [state.status, router]);

  if (state.status !== "authenticated") {
    return (
      <div className="flex items-center justify-center gap-2 py-24 text-sm text-[#605850]" role="status">
        <Loader2 className="w-4 h-4 animate-spin" aria-hidden /> Checking your session…
      </div>
    );
  }
  if (state.user.role !== role) {
    return (
      <div className="max-w-md mx-auto py-24 px-4 text-center text-sm text-[#605850]">
        <p className="mb-3">This page is for {role === "student" ? "student" : "company"} accounts.</p>
        <Link href="/" className="text-[#c2652a] font-semibold hover:underline">Back to home</Link>
      </div>
    );
  }
  return <>{children}</>;
}
