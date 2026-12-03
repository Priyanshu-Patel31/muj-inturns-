"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, Building2, Loader2, Plus } from "lucide-react";
import { RequireRole } from "@/lib/auth/RequireRole";
import { describeError } from "@/lib/api/client";
import * as api from "@/lib/api/endpoints";
import type { CompanyProfile, Role } from "@/lib/api/types";
import { useApp } from "@/context/AppContext";
import { RoleForm } from "@/components/recruiter/RoleForm";
import { ApplicantsPanel } from "@/components/recruiter/ApplicantsPanel";

type View = { kind: "applicants" } | { kind: "edit" } | { kind: "new" };

function CompanyProfileCard() {
  const { showToast } = useApp();
  const [open, setOpen] = useState(false);
  const [company, setCompany] = useState<CompanyProfile | null>(null);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [website, setWebsite] = useState("");
  const [location, setLocation] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const fill = (c: CompanyProfile) => {
    setCompany(c);
    setName(c.name);
    setDescription(c.description ?? "");
    setWebsite(c.website ?? "");
    setLocation(c.location ?? "");
  };

  useEffect(() => {
    const c = new AbortController();
    api
      .getCompany(c.signal)
      .then(fill)
      .catch((e: unknown) => {
        if (!c.signal.aborted) setError(describeError(e));
      });
    return () => c.abort();
  }, []);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      // PATCH: `null` clears a field, so an emptied box clears it.
      fill(
        await api.updateCompany({
          name: name.trim(),
          description: description.trim() || null,
          website: website.trim() || null,
          location: location.trim() || null,
        }),
      );
      showToast("Company profile saved", "Students see the name, description, website and location, never your login email.", "success");
    } catch (err) {
      setError(describeError(err));
    } finally {
      setBusy(false);
    }
  };

  const field =
    "h-10 w-full rounded-xl border border-[#d8d0c8] bg-white px-3 text-sm text-[#2A2421] focus:outline-none focus:ring-2 focus:ring-[#c2652a]/30";

  return (
    <div className="bg-white border-b border-[#d8d0c8]/70 px-4 sm:px-6 py-4">
      <div className="max-w-7xl mx-auto">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 rounded-2xl bg-[#fbe8d8] border border-[#f0a878]/50 flex items-center justify-center">
              <Building2 className="w-6 h-6 text-[#c2652a]" aria-hidden />
            </div>
            <div>
              <h1 className="text-xl font-bold font-headline text-[#2A2421]">Recruiter suite</h1>
              <p className="text-xs text-[#605850]">
                {company ? company.name : "Loading…"} · this prototype does not verify companies
              </p>
            </div>
          </div>
          <button
            onClick={() => setOpen((v) => !v)}
            aria-expanded={open}
            className="px-3 py-1.5 rounded-lg border border-[#d8d0c8] bg-white hover:bg-[#f6f0e8] text-xs font-semibold"
          >
            {open ? "Hide company profile" : "Edit company profile"}
          </button>
        </div>
        {open && (
          <form onSubmit={save} className="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-3 max-w-3xl">
            {error && (
              <div role="alert" className="sm:col-span-2 flex gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800">
                <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" aria-hidden /> {error}
              </div>
            )}
            <label className="text-xs font-semibold text-[#605850]">
              Company name
              <input className={`${field} mt-1`} value={name} onChange={(e) => setName(e.target.value)} maxLength={150} required />
            </label>
            <label className="text-xs font-semibold text-[#605850]">
              Location
              <input className={`${field} mt-1`} value={location} onChange={(e) => setLocation(e.target.value)} maxLength={120} />
            </label>
            <label className="text-xs font-semibold text-[#605850] sm:col-span-2">
              Website (https://…)
              <input className={`${field} mt-1`} value={website} onChange={(e) => setWebsite(e.target.value)} />
            </label>
            <label className="text-xs font-semibold text-[#605850] sm:col-span-2">
              About
              <textarea
                className="mt-1 w-full rounded-xl border border-[#d8d0c8] bg-white p-3 text-sm focus:outline-none focus:ring-2 focus:ring-[#c2652a]/30"
                rows={3}
                maxLength={2000}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
            </label>
            <div className="sm:col-span-2">
              <button disabled={busy} className="px-4 py-2 rounded-xl bg-[#c2652a] hover:bg-[#b05721] disabled:opacity-50 text-white font-bold text-sm">
                Save company profile
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}

function RecruiterView() {
  const [roles, setRoles] = useState<Role[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [view, setView] = useState<View>({ kind: "applicants" });
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const c = new AbortController();
    setLoading(true);
    setError(null);
    api
      .listCompanyRoles(c.signal)
      .then((r) => {
        setRoles(r.items);
        setLoading(false);
      })
      .catch((e: unknown) => {
        if (c.signal.aborted) return;
        setError(describeError(e));
        setLoading(false);
      });
    return () => c.abort();
  }, [reloadKey]);

  const reload = useCallback(() => setReloadKey((k) => k + 1), []);
  const selected = roles.find((r) => r.id === selectedId) ?? (view.kind === "new" ? null : roles[0] ?? null);

  return (
    <div className="w-full min-h-[calc(100vh-120px)] bg-[#FAF8F5] pb-12">
      <CompanyProfileCard />

      <div className="max-w-7xl mx-auto px-4 sm:px-6 pt-6 grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <aside className="lg:col-span-4 space-y-3" aria-label="Your roles">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-bold uppercase tracking-wider text-[#605850]">Your roles ({roles.length})</h2>
            <button
              onClick={() => setView({ kind: "new" })}
              className="px-3 py-1.5 rounded-lg bg-[#c2652a] hover:bg-[#b05721] text-white text-xs font-bold flex items-center gap-1.5"
            >
              <Plus className="w-3.5 h-3.5" aria-hidden /> New role
            </button>
          </div>

          {error && (
            <div role="alert" className="flex gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800">
              <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" aria-hidden /> {error}
            </div>
          )}
          {loading ? (
            <div className="flex items-center gap-2 py-8 text-sm text-[#605850]" role="status">
              <Loader2 className="w-4 h-4 animate-spin" aria-hidden /> Loading roles…
            </div>
          ) : roles.length === 0 && !error ? (
            <p className="text-sm text-[#605850] bg-white rounded-2xl border border-[#d8d0c8] p-5">
              You have not posted a role yet. Click &quot;New role&quot; to post one. Students only see roles that are open.
            </p>
          ) : (
            roles.map((r) => {
              const isSel = view.kind !== "new" && selected?.id === r.id;
              return (
                <button
                  key={r.id}
                  type="button"
                  aria-pressed={isSel}
                  onClick={() => {
                    setSelectedId(r.id);
                    setView({ kind: "applicants" });
                  }}
                  className={`block w-full text-left p-4 rounded-2xl border bg-white ${
                    isSel ? "border-[#c2652a] ring-2 ring-[#c2652a]/20 shadow-md" : "border-[#d8d0c8]/70 hover:border-[#9a9088]"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="text-sm font-bold text-[#2A2421] line-clamp-1">{r.title}</h3>
                    <span
                      className={`shrink-0 px-2 py-0.5 rounded-full text-[10px] font-bold border ${
                        r.is_active ? "bg-[#ecfdf5] text-[#047857] border-[#6ee7b7]" : "bg-[#f6f0e8] text-[#605850] border-[#d8d0c8]"
                      }`}
                    >
                      {r.is_active ? "Open" : "Closed"}
                    </span>
                  </div>
                  <p className="text-xs text-[#605850] mt-1">{r.skills.map((s) => s.name).slice(0, 4).join(", ")}</p>
                </button>
              );
            })
          )}
        </aside>

        <section className="lg:col-span-8 bg-white rounded-2xl border border-[#d8d0c8]/70 shadow-sm p-6 sm:p-8" aria-label="Role details">
          {view.kind === "new" ? (
            <RoleForm
              role={null}
              onCancel={() => setView({ kind: "applicants" })}
              onDeleted={() => undefined}
              onSaved={(saved) => {
                setSelectedId(saved.id);
                setView({ kind: "applicants" });
                reload();
              }}
            />
          ) : !selected ? (
            <p className="text-sm text-[#605850]">Post a role to start receiving applications.</p>
          ) : view.kind === "edit" ? (
            <RoleForm
              key={selected.id}
              role={selected}
              onCancel={() => setView({ kind: "applicants" })}
              onDeleted={() => {
                setSelectedId(null);
                setView({ kind: "applicants" });
                reload();
              }}
              onSaved={() => {
                setView({ kind: "applicants" });
                reload();
              }}
            />
          ) : (
            <div className="space-y-6">
              <div className="flex flex-wrap items-start justify-between gap-3 pb-4 border-b border-[#f2ece4]">
                <div>
                  <h2 className="text-xl font-bold font-headline text-[#2A2421]">{selected.title}</h2>
                  <p className="text-xs text-[#605850]">
                    {selected.is_active ? "Open for applications" : "Closed: students cannot see or apply to it"}
                    {selected.location ? ` · ${selected.location}` : ""}
                  </p>
                </div>
                <button
                  onClick={() => setView({ kind: "edit" })}
                  className="px-3 py-1.5 rounded-lg border border-[#d8d0c8] bg-white hover:bg-[#f6f0e8] text-xs font-semibold"
                >
                  Edit role
                </button>
              </div>
              <ApplicantsPanel role={selected} />
            </div>
          )}
        </section>
      </div>
    </div>
  );
}

export default function RecruiterPage() {
  return (
    <RequireRole role="company">
      <RecruiterView />
    </RequireRole>
  );
}
