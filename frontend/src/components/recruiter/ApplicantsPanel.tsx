"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { AlertTriangle, ChevronLeft, ChevronRight, Download, Loader2 } from "lucide-react";
import { describeError } from "@/lib/api/client";
import * as api from "@/lib/api/endpoints";
import type { ApplicationStatus, CompanyApplication, CompanyDecision, Role } from "@/lib/api/types";
import { useApp } from "@/context/AppContext";

const PER_PAGE = 10;
const pct = (v: number) => `${v.toFixed(1).replace(/\.0$/, "")}%`;
const STATUSES: ApplicationStatus[] = ["applied", "shortlisted", "accepted", "rejected", "withdrawn"];
const STATUS_STYLE: Record<ApplicationStatus, string> = {
  applied: "bg-[#eff6ff] text-[#1d4ed8] border-[#bfdbfe]",
  shortlisted: "bg-[#fef9c3] text-[#854d0e] border-[#fde68a]",
  accepted: "bg-[#ecfdf5] text-[#047857] border-[#6ee7b7]",
  rejected: "bg-[#fef2f2] text-[#b91c1c] border-[#fecaca]",
  withdrawn: "bg-[#f6f0e8] text-[#605850] border-[#d8d0c8]",
};
const DECISION_LABEL: Record<CompanyDecision, string> = {
  shortlisted: "Shortlist",
  accepted: "Accept",
  rejected: "Reject",
};

export function ApplicantsPanel({ role }: { role: Role }) {
  const { showToast } = useApp();
  const [status, setStatus] = useState<ApplicationStatus | "">("");
  const [page, setPage] = useState(1);
  const [sortBest, setSortBest] = useState(false);
  const [items, setItems] = useState<CompanyApplication[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  // A different role starts again from page 1 with no filter.
  useEffect(() => {
    setPage(1);
    setStatus("");
  }, [role.id]);

  useEffect(() => {
    const c = new AbortController();
    setLoading(true);
    setError(null);
    api
      .listApplicants(role.id, { page, perPage: PER_PAGE, status: status || undefined }, c.signal)
      .then((r) => {
        setItems(r.items);
        setTotal(r.total);
        setLoading(false);
      })
      .catch((e: unknown) => {
        if (c.signal.aborted) return;
        setError(describeError(e));
        setLoading(false);
      });
    return () => c.abort();
  }, [role.id, page, status, reloadKey]);

  const shown = useMemo(() => {
    if (!sortBest) return items;
    return [...items].sort((a, b) => (b.match?.score ?? -1) - (a.match?.score ?? -1));
  }, [items, sortBest]);

  const decide = useCallback(
    async (app: CompanyApplication, decision: CompanyDecision) => {
      if (busyId !== null) return;
      if (
        decision !== "shortlisted" &&
        !window.confirm(`${DECISION_LABEL[decision]} ${app.student.full_name}? The student will see the new status.`)
      )
        return;
      setBusyId(app.id);
      try {
        await api.setApplicationStatus(app.id, decision);
        setReloadKey((k) => k + 1);
        showToast("Status updated", `${app.student.full_name}: ${decision}.`, "success");
      } catch (e) {
        showToast("Could not update", describeError(e), "warning");
      } finally {
        setBusyId(null);
      }
    },
    [busyId, showToast],
  );

  const download = async (app: CompanyApplication) => {
    try {
      const blob = await api.downloadApplicantResume(app.id);
      const ext = blob.type.includes("pdf") ? "pdf" : "docx";
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `resume-application-${app.id}.${ext}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      showToast("Could not download", describeError(e), "warning");
    }
  };

  const lastPage = Math.max(1, Math.ceil(total / PER_PAGE));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-bold font-headline text-[#2A2421]">Applicants ({total})</h2>
        <div className="flex flex-wrap items-center gap-3 text-xs">
          <select
            aria-label="Status filter"
            value={status}
            onChange={(e) => {
              setStatus(e.target.value as ApplicationStatus | "");
              setPage(1);
            }}
            className="h-9 rounded-lg border border-[#d8d0c8] bg-white px-2"
          >
            <option value="">All statuses</option>
            {STATUSES.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
          <label className="flex items-center gap-1.5">
            <input type="checkbox" checked={sortBest} onChange={(e) => setSortBest(e.target.checked)} /> Best match first (this page)
          </label>
        </div>
      </div>

      <p className="text-[11px] text-[#9a9088]">
        You see applicants only, never the full student list and never email addresses. Opening a resume is
        recorded. Match scores are frozen at the time the student applied and are self-reported, not verified.
      </p>

      {error && (
        <div role="alert" className="flex gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800">
          <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" aria-hidden /> {error}
        </div>
      )}

      {loading ? (
        <div className="flex items-center gap-2 py-10 text-sm text-[#605850]" role="status">
          <Loader2 className="w-4 h-4 animate-spin" aria-hidden /> Loading applicants…
        </div>
      ) : shown.length === 0 && !error ? (
        <p className="text-sm text-[#605850] py-6">No applicants {status ? `with status "${status}"` : "yet"}.</p>
      ) : (
        <ul className="space-y-3">
          {shown.map((app) => {
            const m = app.match;
            const have = [...(m?.matched_skills?.core ?? []), ...(m?.matched_skills?.secondary ?? [])];
            const missing = [...(m?.missing_skills?.core ?? []), ...(m?.missing_skills?.secondary ?? [])];
            return (
              <li key={app.id} className="rounded-2xl border border-[#d8d0c8]/70 bg-white p-4 space-y-3">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="font-bold text-[#2A2421]">{app.student.full_name}</p>
                    <p className="text-xs text-[#605850]">
                      {[app.student.program, app.student.branch, app.student.academic_year != null ? `Year ${app.student.academic_year}` : null]
                        .filter(Boolean)
                        .join(" · ") || "Profile details not provided"}
                      {app.student.cgpa != null ? ` · CGPA ${app.student.cgpa} (self-reported)` : ""}
                    </p>
                    <p className="text-[11px] text-[#9a9088]">Applied {new Date(app.applied_at).toLocaleString("en-IN")}</p>
                  </div>
                  <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${STATUS_STYLE[app.status]}`}>{app.status}</span>
                </div>

                <div className="rounded-xl bg-[#FAF8F5] border border-[#d8d0c8]/60 p-3 text-xs text-[#605850] space-y-1.5">
                  {m?.score != null ? (
                    <p>
                      <span className="font-semibold text-[#2A2421]">Skill match at application: {pct(m.score)}</span>
                      {m.tier != null && ` · Tier ${m.tier}${m.tier_label ? ` (${m.tier_label})` : ""}`}
                      {m.cosine != null && m.coverage != null && ` · cosine ${pct(m.cosine)} · coverage ${pct(m.coverage)}`}
                    </p>
                  ) : (
                    <p>No match details were stored.</p>
                  )}
                  {have.length > 0 && <p>Has: {have.join(", ")}</p>}
                  {missing.length > 0 && <p>Missing: {missing.join(", ")}</p>}
                </div>

                {app.note && (
                  <div>
                    <p className="text-[11px] font-semibold text-[#605850]">Note from the student</p>
                    {/* Plain text: React escapes it, so the note can never run as markup. */}
                    <p className="text-sm text-[#2A2421] whitespace-pre-line break-words">{app.note}</p>
                  </div>
                )}

                <div className="flex flex-wrap items-center gap-2">
                  {app.resume.available && (
                    <button
                      onClick={() => download(app)}
                      className="px-3 py-1.5 rounded-lg border border-[#d8d0c8] bg-white hover:bg-[#f6f0e8] text-xs font-semibold flex items-center gap-1.5"
                    >
                      <Download className="w-3.5 h-3.5" aria-hidden /> Resume
                    </button>
                  )}
                  {app.resume.available && app.resume.changed_since_applied && (
                    <span className="text-[11px] text-[#854d0e]">The student replaced their resume after applying.</span>
                  )}
                  {!app.resume.available && <span className="text-[11px] text-[#9a9088]">Resume not available</span>}
                  <span className="ml-auto flex gap-2">
                    {app.allowed_statuses.map((d) => (
                      <button
                        key={d}
                        onClick={() => decide(app, d)}
                        disabled={busyId !== null}
                        className={`px-3 py-1.5 rounded-lg text-xs font-bold disabled:opacity-50 ${
                          d === "rejected"
                            ? "border border-red-200 text-red-700 bg-white"
                            : "bg-[#c2652a] hover:bg-[#b05721] text-white"
                        }`}
                      >
                        {DECISION_LABEL[d]}
                      </button>
                    ))}
                  </span>
                </div>
              </li>
            );
          })}
        </ul>
      )}

      <div className="flex items-center justify-between">
        <button
          disabled={page <= 1}
          onClick={() => setPage((p) => p - 1)}
          className="px-3 py-1.5 rounded-lg border border-[#d8d0c8] bg-white text-xs font-semibold disabled:opacity-40 flex items-center gap-1"
        >
          <ChevronLeft className="w-3.5 h-3.5" aria-hidden /> Previous
        </button>
        <span className="text-xs text-[#605850]">
          Page {page} of {lastPage}
        </span>
        <button
          disabled={page >= lastPage}
          onClick={() => setPage((p) => p + 1)}
          className="px-3 py-1.5 rounded-lg border border-[#d8d0c8] bg-white text-xs font-semibold disabled:opacity-40 flex items-center gap-1"
        >
          Next <ChevronRight className="w-3.5 h-3.5" aria-hidden />
        </button>
      </div>
    </div>
  );
}
