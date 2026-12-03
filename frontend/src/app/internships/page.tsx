"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Briefcase,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  GraduationCap,
  Loader2,
  MapPin,
  Search,
  Sparkles,
} from "lucide-react";
import { RequireRole } from "@/lib/auth/RequireRole";
import { describeError } from "@/lib/api/client";
import * as api from "@/lib/api/endpoints";
import type { GapReport, MatchItem, StudentApplication, Tier } from "@/lib/api/types";
import { useApp } from "@/context/AppContext";
import ExternalResumeTool from "@/components/ExternalResumeTool";

const PER_PAGE = 10;
const pct = (v: number) => `${v.toFixed(1).replace(/\.0$/, "")}%`;
const TIER_STYLE: Record<Tier, string> = {
  1: "bg-[#ecfdf5] text-[#047857] border-[#6ee7b7]",
  2: "bg-[#eff6ff] text-[#1d4ed8] border-[#bfdbfe]",
  3: "bg-[#f6f0e8] text-[#605850] border-[#d8d0c8]",
};
const money = (n: number | null) => (n == null ? "Not stated" : `₹${n.toLocaleString("en-IN")}/month`);

const errorText = describeError;

// Only http(s) links are made clickable. A "javascript:" URL stored by a bad actor would otherwise run on click.
const safeUrl = (url: string | null): string | null => (url && /^https?:\/\//i.test(url) ? url : null);

function Chips({ names, kind }: { names: string[]; kind: "have" | "missing" }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {names.map((n) => (
        <span
          key={n}
          className={`px-2 py-0.5 rounded-md text-[11px] font-medium border ${
            kind === "have"
              ? "bg-[#ecfdf5] text-[#047857] border-[#6ee7b7]/60"
              : "bg-[#fef2f2] text-[#b91c1c] border-[#fecaca]"
          }`}
        >
          {kind === "have" ? "✓" : "✗"} {n}
        </span>
      ))}
    </div>
  );
}

function Bar({ label, value }: { label: string; value: number | null }) {
  return (
    <div>
      <div className="flex justify-between text-[11px] text-[#605850] mb-1">
        <span>{label}</span>
        <span className="font-semibold text-[#2A2421]">{value == null ? "not used (no resume)" : pct(value)}</span>
      </div>
      <div className="h-1.5 w-full bg-[#e6e0d6] rounded-full overflow-hidden">
        <div className="h-full bg-[#c2652a] rounded-full" style={{ width: `${Math.min(100, Math.max(0, value ?? 0))}%` }} />
      </div>
    </div>
  );
}

function InternshipsView() {
  const { showToast } = useApp();
  const [page, setPage] = useState(1);
  const [tier, setTier] = useState<Tier | undefined>(undefined);
  const [eligibleOnly, setEligibleOnly] = useState(false);
  const [filter, setFilter] = useState("");
  const [items, setItems] = useState<MatchItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [applications, setApplications] = useState<StudentApplication[]>([]);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [gap, setGap] = useState<GapReport | null>(null);
  const [gapLoading, setGapLoading] = useState(false);
  const [gapError, setGapError] = useState<string | null>(null);

  // One request per filter change; an older, slower response must never overwrite a newer one.
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);
    api
      .getMatches({ page, perPage: PER_PAGE, tier, eligibleOnly }, controller.signal)
      .then((r) => {
        setItems(r.items);
        setTotal(r.total);
        setLoading(false);
      })
      .catch((e: unknown) => {
        if (controller.signal.aborted) return;
        setError(errorText(e));
        setLoading(false);
      });
    return () => controller.abort();
  }, [page, tier, eligibleOnly]);

  const loadApplications = useCallback((signal?: AbortSignal) => {
    api
      .listMyApplications(signal)
      .then((r) => setApplications(r.items))
      .catch((e: unknown) => {
        if (signal?.aborted) return;
        console.warn("Could not load applications", e instanceof Error ? e.name : "unknown");
      });
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    loadApplications(controller.signal);
    return () => controller.abort();
  }, [loadApplications]);

  const appByRole = useMemo(() => new Map(applications.map((a) => [a.role.id, a])), [applications]);

  const visible = useMemo(() => {
    const q = filter.trim().toLowerCase();
    if (!q) return items;
    return items.filter(
      ({ role }) =>
        role.title.toLowerCase().includes(q) ||
        role.company.name.toLowerCase().includes(q) ||
        role.skills.some((s) => s.name.toLowerCase().includes(q)),
    );
  }, [items, filter]);

  const selected = visible.find((i) => i.role.id === selectedId) ?? visible[0] ?? null;
  const application = selected ? appByRole.get(selected.role.id) : undefined;
  const lastPage = Math.max(1, Math.ceil(total / PER_PAGE));
  const activeCount = applications.filter((a) => a.status !== "withdrawn").length;

  const selectedRoleId = selected?.role.id ?? null;
  // A gap report belongs to one role: forget it when another role is selected.
  useEffect(() => {
    setGap(null);
    setGapError(null);
  }, [selectedRoleId]);

  const loadGap = async () => {
    if (selectedRoleId === null || gapLoading) return;
    setGapLoading(true);
    setGapError(null);
    try {
      setGap(await api.getGapReport(selectedRoleId));
    } catch (e) {
      setGapError(errorText(e));
    } finally {
      setGapLoading(false);
    }
  };

  const apply = async () => {
    if (!selected || busy) return;
    setBusy(true);
    try {
      await api.applyToRole(selected.role.id, note.trim() || undefined);
      setNote("");
      loadApplications();
      showToast("Application sent", `Applied to ${selected.role.title} at ${selected.role.company.name}.`, "success");
    } catch (e) {
      showToast("Could not apply", errorText(e), "warning");
    } finally {
      setBusy(false);
    }
  };

  const withdraw = async () => {
    if (!application || busy) return;
    if (!window.confirm("Withdraw this application? You will not be able to apply to this role again.")) return;
    setBusy(true);
    try {
      await api.withdrawApplication(application.id);
      loadApplications();
      showToast("Application withdrawn", "The company can no longer open your resume for this role.", "info");
    } catch (e) {
      showToast("Could not withdraw", errorText(e), "warning");
    } finally {
      setBusy(false);
    }
  };

  const unmet = selected
    ? [
        selected.match.eligibility.cgpa === "not_met" && `Minimum CGPA ${selected.role.min_cgpa}`,
        selected.match.eligibility.branch === "not_met" && `Open to ${selected.role.required_branch} only`,
      ].filter(Boolean)
    : [];
  const profileUnknown =
    selected && (selected.match.eligibility.cgpa === "unknown" || selected.match.eligibility.branch === "unknown");
  const canApply = !!selected && !application && unmet.length === 0;

  const field =
    "h-10 rounded-xl bg-[#FAF8F5] text-sm text-[#2A2421] border border-[#d8d0c8] focus:outline-none focus:ring-2 focus:ring-[#c2652a]/30";

  return (
    <div className="w-full min-h-[calc(100vh-120px)] bg-[#FAF8F5] pb-12">
      <div className="bg-white border-b border-[#d8d0c8]/70 px-4 sm:px-6 py-4 shadow-xs">
        <div className="max-w-7xl mx-auto flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-12 h-12 rounded-2xl bg-[#fbe8d8] border border-[#f0a878]/50 flex items-center justify-center">
              <GraduationCap className="w-6 h-6 text-[#c2652a]" aria-hidden />
            </div>
            <div>
              <h1 className="text-xl font-bold font-headline text-[#2A2421]">Internships matched to you</h1>
              <p className="text-xs text-[#605850]">
                Scores come from the skills and courses you declared. Nothing is verified.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 text-xs font-semibold text-[#2A2421]">
            <span className="px-3 py-1.5 rounded-xl bg-[#f6f0e8] border border-[#d8d0c8]/70">
              Roles: <strong>{total}</strong>
            </span>
            <span className="px-3 py-1.5 rounded-xl bg-[#f6f0e8] border border-[#d8d0c8]/70">
              Active applications: <strong>{activeCount}</strong>
            </span>
          </div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 pt-6">
        <div className="bg-white p-3 sm:p-4 rounded-2xl border border-[#d8d0c8]/70 shadow-xs mb-6 flex flex-col md:flex-row gap-3 md:items-center">
          <div className="relative flex-1">
            <Search className="absolute left-3.5 top-3 text-[#9a9088] w-4 h-4" aria-hidden />
            <input
              type="text"
              aria-label="Filter roles on this page"
              placeholder="Filter this page by title, company or skill"
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              className={`${field} w-full pl-10 pr-4`}
            />
          </div>
          <select
            aria-label="Tier"
            value={tier ?? ""}
            onChange={(e) => {
              setTier(e.target.value ? (Number(e.target.value) as Tier) : undefined);
              setPage(1);
            }}
            className={`${field} px-3`}
          >
            <option value="">All tiers</option>
            <option value="1">Tier 1 (strong match)</option>
            <option value="2">Tier 2 (good match)</option>
            <option value="3">Tier 3 (partial match)</option>
          </select>
          <label className="flex items-center gap-2 text-sm text-[#2A2421]">
            <input
              type="checkbox"
              checked={eligibleOnly}
              onChange={(e) => {
                setEligibleOnly(e.target.checked);
                setPage(1);
              }}
            />
            Only roles I am eligible for
          </label>
        </div>

        {error && (
          <div role="alert" className="mb-4 flex gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800">
            <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" aria-hidden /> {error}
          </div>
        )}

        {loading ? (
          <div className="flex items-center justify-center gap-2 py-20 text-sm text-[#605850]" role="status">
            <Loader2 className="w-4 h-4 animate-spin" aria-hidden /> Loading roles…
          </div>
        ) : visible.length === 0 && !error ? (
          <div className="bg-white p-8 rounded-2xl border border-[#d8d0c8] text-center max-w-xl mx-auto">
            <Briefcase className="w-8 h-8 text-[#9a9088] mx-auto mb-2" aria-hidden />
            <h2 className="text-sm font-bold text-[#2A2421]">No roles to show</h2>
            <p className="text-xs text-[#605850] mt-1">
              {total === 0
                ? "No active roles match these filters yet. Companies need to post roles, and you need skills on your profile to get a match."
                : "Nothing on this page matches your filter text."}
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <div className="lg:col-span-5 space-y-3">
              <div className="flex items-center justify-between px-1 text-xs">
                <span className="font-bold uppercase tracking-wider text-[#605850]">
                  Page {page} of {lastPage}
                </span>
                <span className="text-[#605850]">Ordered by ranking score</span>
              </div>

              {visible.map(({ role, match }) => {
                const isSel = selected?.role.id === role.id;
                const app = appByRole.get(role.id);
                return (
                  <button
                    key={role.id}
                    type="button"
                    onClick={() => setSelectedId(role.id)}
                    aria-pressed={isSel}
                    className={`block w-full text-left p-4 rounded-2xl border transition-all ${
                      isSel
                        ? "bg-white border-[#c2652a] shadow-md ring-2 ring-[#c2652a]/20"
                        : "bg-white border-[#d8d0c8]/70 hover:border-[#9a9088]"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <h3 className="text-sm font-bold text-[#2A2421] line-clamp-1">{role.title}</h3>
                        <p className="text-xs text-[#605850]">{role.company.name}</p>
                      </div>
                      <span className={`shrink-0 inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-bold border ${TIER_STYLE[match.tier]}`}>
                        <Sparkles className="w-3 h-3" aria-hidden /> {pct(match.score)}
                      </span>
                    </div>
                    <div className="mt-3 flex items-center justify-between text-xs border-t border-[#f2ece4] pt-2.5">
                      <span className="font-bold text-[#2A2421]">{money(role.stipend_per_month)}</span>
                      {app && app.status !== "withdrawn" ? (
                        <span className="text-[#2e7d32] font-semibold flex items-center gap-1">
                          <CheckCircle2 className="w-3 h-3" aria-hidden /> {app.status}
                        </span>
                      ) : app ? (
                        <span className="text-[#605850]">withdrawn</span>
                      ) : null}
                    </div>
                    <div className="mt-2.5 flex flex-wrap gap-1">
                      {role.skills.slice(0, 4).map((s) => (
                        <span key={s.id} className="px-2 py-0.5 rounded-md text-[10px] font-medium bg-[#f6f0e8] text-[#605850] border border-[#d8d0c8]/50">
                          {s.name}
                        </span>
                      ))}
                    </div>
                  </button>
                );
              })}

              <div className="flex items-center justify-between pt-1">
                <button
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                  className="px-3 py-1.5 rounded-lg border border-[#d8d0c8] bg-white text-xs font-semibold disabled:opacity-40 flex items-center gap-1"
                >
                  <ChevronLeft className="w-3.5 h-3.5" aria-hidden /> Previous
                </button>
                <button
                  disabled={page >= lastPage}
                  onClick={() => setPage((p) => p + 1)}
                  className="px-3 py-1.5 rounded-lg border border-[#d8d0c8] bg-white text-xs font-semibold disabled:opacity-40 flex items-center gap-1"
                >
                  Next <ChevronRight className="w-3.5 h-3.5" aria-hidden />
                </button>
              </div>
            </div>

            {selected && (
              <section
                aria-label="Role details"
                className="lg:col-span-7 bg-white rounded-2xl border border-[#d8d0c8]/70 shadow-sm p-6 sm:p-8 space-y-6 lg:sticky lg:top-28"
              >
                <div className="pb-5 border-b border-[#f2ece4]">
                  <div className="flex items-center gap-2 mb-1 flex-wrap">
                    <span className={`text-[11px] font-bold px-2.5 py-0.5 rounded-full border ${TIER_STYLE[selected.match.tier]}`}>
                      Tier {selected.match.tier}: {selected.match.tier_label}
                    </span>
                    {selected.role.location && (
                      <span className="text-xs text-[#605850] flex items-center gap-1">
                        <MapPin className="w-3.5 h-3.5 text-[#9a9088]" aria-hidden /> {selected.role.location}
                      </span>
                    )}
                  </div>
                  <h2 className="text-xl sm:text-2xl font-bold font-headline text-[#2A2421]">{selected.role.title}</h2>
                  <p className="text-sm font-semibold text-[#605850] mt-0.5">{selected.role.company.name}</p>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 bg-[#f6f0e8] p-4 rounded-xl border border-[#d8d0c8]/60">
                  <div>
                    <span className="text-[11px] text-[#605850] block">Stipend</span>
                    <span className="text-sm font-bold text-[#2A2421]">{money(selected.role.stipend_per_month)}</span>
                  </div>
                  <div>
                    <span className="text-[11px] text-[#605850] block">Duration</span>
                    <span className="text-sm font-bold text-[#2A2421] flex items-center gap-1">
                      <Clock className="w-3.5 h-3.5 text-[#9a9088]" aria-hidden />
                      {selected.role.duration_weeks != null ? `${selected.role.duration_weeks} weeks` : "Not stated"}
                    </span>
                  </div>
                  <div>
                    <span className="text-[11px] text-[#605850] block">Requirements</span>
                    <span className="text-sm font-bold text-[#2A2421]">
                      {selected.role.min_cgpa != null ? `CGPA ${selected.role.min_cgpa}+` : "No CGPA cutoff"}
                      {selected.role.required_branch ? `, ${selected.role.required_branch}` : ""}
                    </span>
                  </div>
                </div>

                <div className="bg-[#FAF8F5] p-4 rounded-xl border border-[#d8d0c8] space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-[#2A2421]">Skill match (decides the tier)</span>
                    <span className="text-sm font-bold text-[#047857]">{pct(selected.match.score)}</span>
                  </div>
                  <p className="text-[11px] text-[#605850]">
                    Cosine {pct(selected.match.cosine)} · Coverage {pct(selected.match.coverage)}. The tier uses{" "}
                    {selected.match.metric}.
                  </p>
                  <div className="space-y-2 pt-1">
                    <p className="text-[11px] font-semibold text-[#605850]">
                      Ranking score {pct(selected.match.ranking.score)} (only orders the list)
                    </p>
                    <Bar label="Skills" value={selected.match.ranking.components.skill} />
                    <Bar label="Resume wording" value={selected.match.ranking.components.text} />
                    <Bar label="Courses" value={selected.match.ranking.components.courses} />
                    <Bar label="Projects" value={selected.match.ranking.components.projects} />
                  </div>
                  <p className="text-[10px] text-[#9a9088]">
                    Weights are not yet validated against real hiring outcomes.
                  </p>
                </div>

                <div className="space-y-3">
                  {selected.match.matched_skills.core.length + selected.match.matched_skills.secondary.length > 0 && (
                    <div>
                      <h3 className="text-xs font-bold text-[#2A2421] mb-1.5">Skills you have</h3>
                      <Chips names={[...selected.match.matched_skills.core, ...selected.match.matched_skills.secondary]} kind="have" />
                    </div>
                  )}
                  {selected.match.missing_skills.core.length > 0 && (
                    <div>
                      <h3 className="text-xs font-bold text-[#2A2421] mb-1.5">Missing core skills</h3>
                      <Chips names={selected.match.missing_skills.core} kind="missing" />
                    </div>
                  )}
                  {selected.match.missing_skills.secondary.length > 0 && (
                    <div>
                      <h3 className="text-xs font-bold text-[#2A2421] mb-1.5">Missing secondary skills</h3>
                      <Chips names={selected.match.missing_skills.secondary} kind="missing" />
                    </div>
                  )}
                  {selected.match.course_linked_matched.length > 0 && (
                    <p className="text-xs text-[#605850]">
                      Also covered by your coursework (self-reported): {selected.match.course_linked_matched.join(", ")}
                    </p>
                  )}
                </div>


                {selected.match.missing_skills.core.length + selected.match.missing_skills.secondary.length > 0 && (
                  <div className="rounded-xl border border-[#d8d0c8] p-4 space-y-3">
                    <div className="flex items-center justify-between gap-3">
                      <h3 className="text-xs font-bold text-[#2A2421]">How could I improve this match?</h3>
                      {!gap && (
                        <button
                          onClick={loadGap}
                          disabled={gapLoading}
                          className="px-3 py-1.5 rounded-lg border border-[#d8d0c8] bg-white hover:bg-[#f6f0e8] text-xs font-semibold disabled:opacity-50 flex items-center gap-1.5"
                        >
                          {gapLoading && <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden />} Show a plan
                        </button>
                      )}
                    </div>
                    {gapError && <p role="alert" className="text-xs text-red-700">{gapError}</p>}
                    <ExternalResumeTool />
                    {gap && (
                      <div className="space-y-3">
                        <p className="text-xs text-[#605850]">
                          {gap.next_tier
                            ? `Learning the first ${gap.next_tier.after_steps} skill(s) below would move you to Tier ${gap.next_tier.tier} (estimate from the same scoring, not a promise).`
                            : "Learning these skills would raise your skill match, but not enough to change your tier."}
                        </p>
                        <ol className="space-y-3">
                          {gap.steps.map((step) => (
                            <li key={step.skill.id} className="text-xs text-[#605850]">
                              <p className="font-semibold text-[#2A2421]">
                                {step.order}. {step.skill.name}{" "}
                                <span className="font-normal">
                                  ({step.is_core ? "core" : "secondary"}) · +{pct(step.score_gain)} → {pct(step.score_after)} · Tier {step.tier_after}
                                </span>
                              </p>
                              {step.university_courses.length > 0 && (
                                <p className="mt-0.5">
                                  MUJ courses:{" "}
                                  {step.university_courses.map((c) => `${c.code} ${c.name}${c.is_demo ? " (DEMO)" : ""}`).join("; ")}
                                </p>
                              )}
                              {step.resources.length > 0 && (
                                <ul className="mt-0.5 list-disc pl-4">
                                  {step.resources.map((r) => {
                                    const href = safeUrl(r.url);
                                    return (
                                      <li key={`${r.title}-${r.url ?? ""}`}>
                                        {href ? (
                                          <a href={href} target="_blank" rel="noopener noreferrer" className="text-[#c2652a] underline">
                                            {r.title}
                                          </a>
                                        ) : (
                                          r.title
                                        )}
                                        {r.provider ? `, ${r.provider}` : ""}
                                        {r.estimated_hours != null ? ` (~${r.estimated_hours} h)` : ""}
                                        {r.is_demo ? " (DEMO)" : ""}
                                      </li>
                                    );
                                  })}
                                </ul>
                              )}
                            </li>
                          ))}
                        </ol>
                        {gap.data_notice && <p className="text-[11px] font-semibold text-[#c2652a]">{gap.data_notice}</p>}
                      </div>
                    )}
                  </div>
                )}

                <div>
                  <h3 className="text-xs font-bold text-[#2A2421] mb-1.5">About the role</h3>
                  {/* Rendered as plain text: React escapes it, so a company cannot inject markup. */}
                  <p className="text-sm text-[#605850] leading-relaxed whitespace-pre-line">{selected.role.description}</p>
                </div>

                <div className="pt-4 border-t border-[#f2ece4] space-y-3">
                  {unmet.length > 0 && (
                    <p role="note" className="text-xs rounded-lg bg-[#fef2f2] border border-[#fecaca] text-[#b91c1c] p-3">
                      You do not meet: {unmet.join("; ")}. You cannot apply to this role.
                    </p>
                  )}
                  {unmet.length === 0 && profileUnknown && !application && (
                    <p className="text-xs text-[#605850]">
                      Your profile is missing details needed to check this role&apos;s requirements. The server checks again when you apply.
                    </p>
                  )}

                  {application ? (
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <span className="text-sm font-semibold text-[#2A2421]">
                        Your application: <span className="text-[#c2652a]">{application.status}</span>
                        <span className="text-xs text-[#605850] font-normal">
                          {" "}
                          · applied {new Date(application.applied_at).toLocaleDateString("en-IN")}
                        </span>
                      </span>
                      {application.allowed_actions.includes("withdraw") && (
                        <button
                          onClick={withdraw}
                          disabled={busy}
                          className="px-4 py-2 rounded-xl border border-[#d8d0c8] bg-white hover:bg-[#f6f0e8] text-sm font-semibold disabled:opacity-50"
                        >
                          Withdraw
                        </button>
                      )}
                    </div>
                  ) : (
                    <>
                      <label htmlFor="note" className="block text-xs font-semibold text-[#605850]">
                        Note to the company (optional)
                      </label>
                      <textarea
                        id="note"
                        value={note}
                        onChange={(e) => setNote(e.target.value)}
                        maxLength={1000}
                        rows={3}
                        className="w-full rounded-xl border border-[#d8d0c8] bg-white p-3 text-sm focus:outline-none focus:ring-2 focus:ring-[#c2652a]/30"
                      />
                      <button
                        onClick={apply}
                        disabled={!canApply || busy}
                        className="px-6 py-3 rounded-xl bg-[#c2652a] hover:bg-[#b05721] disabled:opacity-50 text-white font-bold text-sm shadow-md flex items-center gap-2"
                      >
                        {busy && <Loader2 className="w-4 h-4 animate-spin" aria-hidden />}
                        Apply to this role
                      </button>
                      <p className="text-[11px] text-[#9a9088]">
                        Applying needs an uploaded resume. The company then sees your name, program, branch, CGPA and a frozen copy of this match, not your email.
                      </p>
                    </>
                  )}
                </div>
              </section>
            )}
          </div>
        )}

        <p className="mt-8 text-center text-xs text-[#9a9088]">
          Matches only use what you have declared. Add skills, courses and a resume in{" "}
          <Link href="/resume" className="underline">Resume &amp; Skills</Link>.
        </p>
      </div>
    </div>
  );
}

export default function InternshipsPage() {
  return (
    <RequireRole role="student">
      <InternshipsView />
    </RequireRole>
  );
}
