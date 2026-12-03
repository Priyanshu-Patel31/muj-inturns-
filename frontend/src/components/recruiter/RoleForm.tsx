"use client";

import React, { useState } from "react";
import { AlertTriangle, Loader2, Plus, Trash2 } from "lucide-react";
import { describeError } from "@/lib/api/client";
import * as api from "@/lib/api/endpoints";
import type { Role, RoleInput } from "@/lib/api/types";
import { BRANCHES } from "@/lib/academic";

const input =
  "h-10 w-full rounded-xl border border-[#d8d0c8] bg-white px-3 text-sm text-[#2A2421] focus:outline-none focus:ring-2 focus:ring-[#c2652a]/30";

interface Row {
  name: string;
  is_core: boolean;
}

/** Create a role (role = null) or replace an existing one. The backend PUT takes the whole role. */
export function RoleForm({
  role,
  onSaved,
  onDeleted,
  onCancel,
}: {
  role: Role | null;
  onSaved: (role: Role) => void;
  onDeleted: () => void;
  onCancel: () => void;
}) {
  const [title, setTitle] = useState(role?.title ?? "");
  const [description, setDescription] = useState(role?.description ?? "");
  const [location, setLocation] = useState(role?.location ?? "");
  const [stipend, setStipend] = useState(role?.stipend_per_month != null ? String(role.stipend_per_month) : "");
  const [weeks, setWeeks] = useState(role?.duration_weeks != null ? String(role.duration_weeks) : "");
  const [minCgpa, setMinCgpa] = useState(role?.min_cgpa != null ? String(role.min_cgpa) : "");
  const [branch, setBranch] = useState(role?.required_branch ?? "");
  const [active, setActive] = useState(role?.is_active ?? true);
  const [skills, setSkills] = useState<Row[]>(
    role ? role.skills.map((s) => ({ name: s.name, is_core: s.is_core })) : [{ name: "", is_core: true }],
  );
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const setRow = (i: number, patch: Partial<Row>) =>
    setSkills((rows) => rows.map((r, idx) => (idx === i ? { ...r, ...patch } : r)));

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (busy) return;
    setError(null);

    const rows = skills.map((r) => ({ name: r.name.trim(), is_core: r.is_core })).filter((r) => r.name);
    const names = rows.map((r) => r.name.toLowerCase());
    // Friendly checks first. The server enforces the same rules again.
    if (rows.length === 0) return setError("Add at least one required skill.");
    if (!rows.some((r) => r.is_core)) return setError("Mark at least one skill as core.");
    if (new Set(names).size !== names.length) return setError("Each skill may be listed only once.");
    if (stipend.trim() !== "" && !/^\d+$/.test(stipend.trim())) return setError("Stipend must be a whole number of rupees.");
    if (weeks.trim() !== "" && !/^\d+$/.test(weeks.trim())) return setError("Duration must be a whole number of weeks.");

    const payload: RoleInput = {
      title: title.trim(),
      description: description.trim(),
      location: location.trim() || null,
      stipend_per_month: stipend.trim() ? Number(stipend) : null,
      duration_weeks: weeks.trim() ? Number(weeks) : null,
      min_cgpa: minCgpa.trim() ? Number(minCgpa) : null,
      required_branch: branch || null,
      is_active: active,
      skills: rows,
    };
    setBusy(true);
    try {
      const saved = role ? await api.updateRole(role.id, payload) : await api.createRole(payload);
      onSaved(saved.role);
    } catch (err) {
      setError(describeError(err));
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    if (!role || busy) return;
    if (!window.confirm("Delete this role permanently? If it has applications the server will refuse; close it instead.")) return;
    setBusy(true);
    setError(null);
    try {
      await api.deleteRole(role.id);
      onDeleted();
    } catch (err) {
      setError(describeError(err));
    } finally {
      setBusy(false);
    }
  };

  const label = "block text-xs font-semibold text-[#605850]";

  return (
    <form onSubmit={submit} className="space-y-4" noValidate>
      <h2 className="text-lg font-bold font-headline text-[#2A2421]">{role ? "Edit role" : "Post a new role"}</h2>
      {error && (
        <div role="alert" className="flex gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800">
          <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" aria-hidden /> <span>{error}</span>
        </div>
      )}

      <label className={label}>
        Title
        <input className={`${input} mt-1`} value={title} onChange={(e) => setTitle(e.target.value)} maxLength={150} required />
      </label>
      <label className={label}>
        Description
        <textarea
          className="mt-1 w-full rounded-xl border border-[#d8d0c8] bg-white p-3 text-sm focus:outline-none focus:ring-2 focus:ring-[#c2652a]/30"
          rows={5}
          maxLength={5000}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          required
        />
      </label>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <label className={label}>
          Location
          <input className={`${input} mt-1`} value={location} onChange={(e) => setLocation(e.target.value)} maxLength={120} />
        </label>
        <label className={label}>
          Stipend per month (₹)
          <input className={`${input} mt-1`} inputMode="numeric" value={stipend} onChange={(e) => setStipend(e.target.value)} />
        </label>
        <label className={label}>
          Duration (weeks, 1 to 52)
          <input className={`${input} mt-1`} inputMode="numeric" value={weeks} onChange={(e) => setWeeks(e.target.value)} />
        </label>
        <label className={label}>
          Minimum CGPA (0 to 10)
          <input className={`${input} mt-1`} type="number" step="0.01" min="0" max="10" value={minCgpa} onChange={(e) => setMinCgpa(e.target.value)} />
        </label>
        <label className={`${label} sm:col-span-2`}>
          Required branch
          <select className={`${input} mt-1`} value={branch} onChange={(e) => setBranch(e.target.value)}>
            <option value="">Any branch</option>
            {BRANCHES.map((b) => (
              <option key={b}>{b}</option>
            ))}
          </select>
        </label>
      </div>

      <fieldset className="space-y-2">
        <legend className="text-xs font-semibold text-[#605850]">Required skills (at least one core)</legend>
        {skills.map((row, i) => (
          <div key={i} className="flex items-center gap-2">
            <input
              aria-label={`Skill ${i + 1}`}
              className={input}
              placeholder="Skill name"
              maxLength={80}
              value={row.name}
              onChange={(e) => setRow(i, { name: e.target.value })}
            />
            <label className="flex items-center gap-1 text-xs text-[#2A2421] shrink-0">
              <input type="checkbox" checked={row.is_core} onChange={(e) => setRow(i, { is_core: e.target.checked })} /> Core
            </label>
            <button
              type="button"
              aria-label={`Remove skill ${i + 1}`}
              onClick={() => setSkills((rows) => rows.filter((_, idx) => idx !== i))}
              disabled={skills.length === 1}
              className="p-2 rounded-lg border border-[#d8d0c8] bg-white disabled:opacity-40"
            >
              <Trash2 className="w-4 h-4" aria-hidden />
            </button>
          </div>
        ))}
        {skills.length < 30 && (
          <button
            type="button"
            onClick={() => setSkills((rows) => [...rows, { name: "", is_core: false }])}
            className="px-3 py-1.5 rounded-lg border border-[#d8d0c8] bg-white text-xs font-semibold flex items-center gap-1.5"
          >
            <Plus className="w-3.5 h-3.5" aria-hidden /> Add skill
          </button>
        )}
        <p className="text-[11px] text-[#9a9088]">Core skills count double in the match. Skill names must exist in the system&apos;s skill list.</p>
      </fieldset>

      <label className="flex items-center gap-2 text-sm text-[#2A2421]">
        <input type="checkbox" checked={active} onChange={(e) => setActive(e.target.checked)} />
        Open for applications (untick to close the role)
      </label>

      <div className="flex flex-wrap gap-2 pt-1">
        <button
          disabled={busy}
          className="px-5 py-2.5 rounded-xl bg-[#c2652a] hover:bg-[#b05721] disabled:opacity-50 text-white font-bold text-sm flex items-center gap-2"
        >
          {busy && <Loader2 className="w-4 h-4 animate-spin" aria-hidden />} {role ? "Save changes" : "Post role"}
        </button>
        <button type="button" onClick={onCancel} className="px-4 py-2.5 rounded-xl border border-[#d8d0c8] bg-white text-sm font-semibold">
          Cancel
        </button>
        {role && (
          <button type="button" onClick={remove} disabled={busy} className="ml-auto px-4 py-2.5 rounded-xl border border-red-200 text-red-700 bg-white text-sm font-semibold disabled:opacity-50">
            Delete role
          </button>
        )}
      </div>
    </form>
  );
}
