"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/lib/auth/AuthContext";
import { Briefcase, FileText, Building2, Lock, LogOut, Menu, X } from "lucide-react";

interface NavLink {
  name: string;
  href: string;
  icon: React.ReactNode;
}

// What a visitor can see depends on the role the SERVER reported. This only chooses which links to
// show; the backend still enforces who may call which endpoint.
function linksFor(role: string | null): NavLink[] {
  if (role === "student") {
    return [
      { name: "Internships", href: "/internships", icon: <Briefcase className="w-4 h-4" /> },
      { name: "Resume & Skills", href: "/resume", icon: <FileText className="w-4 h-4" /> },
    ];
  }
  if (role === "company") {
    return [{ name: "Recruiter Suite", href: "/recruiter", icon: <Building2 className="w-4 h-4" /> }];
  }
  return [{ name: "Sign in", href: "/auth", icon: <Lock className="w-4 h-4" /> }];
}

export function Navbar() {
  const pathname = usePathname();
  const { state, user, logout } = useAuth();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const navLinks = state.status === "loading" ? [] : linksFor(user?.role ?? null);

  const handleLogout = () => {
    logout();
    // A full page load, not a client-side navigation: it drops everything held in memory (loaded
    // roles, applicants, resume text) so nothing from this session can be seen after signing out.
    window.location.assign("/");
  };

  return (
    <header className="sticky top-0 z-40 bg-[#FAF8F5]/90 backdrop-blur-md border-b border-[#d8d0c8]/70">
      <div className="bg-[#f2ece4] border-b border-[#e6e0d6] px-4 py-1 text-xs text-[#605850]">
        <div className="max-w-7xl mx-auto">
          Student project (PBL-3). Not an official Manipal University Jaipur service.
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 py-2.5 flex items-center justify-between gap-4">
        <Link href="/" className="flex items-center gap-3 group shrink-0">
          <span
            aria-hidden
            className="h-10 w-10 rounded-lg bg-[#c2652a] text-white grid place-items-center font-bold font-[family-name:var(--font-headline)] text-lg"
          >
            MI
          </span>
          <span className="flex flex-col">
            <span className="font-bold text-base tracking-tight text-[#2A2421] group-hover:text-[#c2652a] transition-colors">
              MUJ INTURNS
            </span>
            <span className="text-[11px] text-[#605850] font-medium hidden sm:block">
              Course-integrated internship matching
            </span>
          </span>
        </Link>

        <nav className="hidden md:flex items-center gap-1 bg-[#f6f0e8] p-1 rounded-xl border border-[#d8d0c8]/60" aria-label="Main">
          {navLinks.map((link) => {
            const isActive = pathname === link.href;
            return (
              <Link
                key={link.href}
                href={link.href}
                className={`flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                  isActive ? "bg-white text-[#2A2421] shadow-xs" : "text-[#605850] hover:text-[#2A2421] hover:bg-white/60"
                }`}
              >
                {link.icon}
                <span>{link.name}</span>
              </Link>
            );
          })}
        </nav>

        <div className="flex items-center gap-2">
          {user && (
            <div className="hidden sm:flex items-center gap-2">
              <div className="text-right leading-tight">
                <span className="block text-[10px] uppercase tracking-wider text-[#605850]">{user.role}</span>
                <span className="block text-xs font-semibold text-[#2A2421] max-w-[180px] truncate">{user.email}</span>
              </div>
              <button
                onClick={handleLogout}
                className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-white hover:bg-[#f6f0e8] text-[#2A2421] text-xs font-semibold border border-[#d8d0c8] shadow-xs"
              >
                <LogOut className="w-3.5 h-3.5 text-[#c2652a]" aria-hidden /> Sign out
              </button>
            </div>
          )}
          <button
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            className="md:hidden p-2 rounded-lg bg-[#f6f0e8] text-[#2A2421] border border-[#d8d0c8]"
            aria-label="Toggle navigation menu"
            aria-expanded={mobileMenuOpen}
          >
            {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>
      </div>

      {mobileMenuOpen && (
        <div className="md:hidden border-t border-[#d8d0c8] bg-white px-4 py-3 space-y-2">
          {navLinks.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              onClick={() => setMobileMenuOpen(false)}
              className={`flex items-center gap-2.5 p-2.5 rounded-lg text-sm font-semibold ${
                pathname === link.href ? "bg-[#fbe8d8] text-[#c2652a]" : "text-[#2A2421] hover:bg-[#f6f0e8]"
              }`}
            >
              {link.icon}
              <span>{link.name}</span>
            </Link>
          ))}
          {user && (
            <div className="pt-2 border-t border-[#e6e0d6] flex items-center justify-between gap-2 text-xs text-[#605850]">
              <span className="truncate">{user.email}</span>
              <button onClick={handleLogout} className="px-2.5 py-1 rounded bg-[#c2652a] text-white font-semibold flex items-center gap-1.5 shrink-0">
                <LogOut className="w-3 h-3" aria-hidden /> Sign out
              </button>
            </div>
          )}
        </div>
      )}
    </header>
  );
}
