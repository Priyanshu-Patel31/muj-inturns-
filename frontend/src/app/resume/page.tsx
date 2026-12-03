"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, Download, Loader2, Trash2, Upload, X } from "lucide-react";
import { RequireRole } from "@/lib/auth/RequireRole";
import { ApiError, describeError } from "@/lib/api/client";
import * as api from "@/lib/api/endpoints";
import type {
  CompletedCourse,
  ResumeInfo,
  SkillEntry,
  SkillSuggestion,
  StudentProfile,
} from "@/lib/api/types";
import { useApp } from "@/context/AppContext";
import ExternalResumeTool from "@/components/ExternalResumeTool";

// Must match the backend lists (app/common/academic.py). The server validates again.
const PROGRAMS = ["B.Tech", "M.Tech", "BCA", "MCA"];
const BRANCHES = [
  "Computer Science and Engineering",
  "Computer Science and Engineering (Data Science)",
  "Information Technology",
  "Electronics and Communication Engineering",
  "Mechanical Engineering",
];
const GRADES = ["O", "A+", "A", "B+", "B", "C", "D"];
const MAX_RESUME_BYTES = 4 * 1024 * 1024;

const card = "bg-white rounded-2xl border border-[#d8d0c8]/70 shadow-xs p-5 sm:p-6 space-y-4";
const input =
  "h-10 w-full rounded-xl border border-[#d8d0c8] bg-white px-3 text-sm text-[#2A2421] focus:outline-none focus:ring-2 focus:ring-[#c2652a]/30";
const primaryBtn =
  "px-4 py-2 rounded-xl bg-[#c2652a] hover:bg-[#b05721] disabled:opacity-50 text-white font-bold text-sm flex items-center gap-2";
const ghostBtn =
  "px-3 py-1.5 rounded-lg border border-[#d8d0c8] bg-white hover:bg-[#f6f0e8] text-xs font-semibold disabled:opacity-50 flex items-center gap-1.5";

function Notice({ text }: { text: string }) {
  return (
    <div role="alert" className="flex gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800">
      <AlertTriangle className="w-4 h-4 mt-0.5 shrink-0" aria-hidden /> <span>{text}</span>
    </div>
  );
}

function Heading({ title, hint }: { title: string; hint?: string }) {
  return (
    <div>
      <h2 className="text-lg font-bold font-headline text-[#2A2421]">{title}</h2>
      {hint && <p className="text-xs text-[#605850] mt-0.5">{hint}</p>}
    </div>
  );
}

// ---- profile -----------------------------------------------------------------------

function ProfileSection() {
  const { showToast } = useApp();
  const [profile, setProfile] = useState<StudentProfile | null>(null);
  const [program, setProgram] = useState("");
  const [branch, setBranch] = useState("");
  const [cgpa, setCgpa] = useState("");
  const [year, setYear] = useState("");
  const [location, setLocation] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const fill = (p: StudentProfile) => {
    setProfile(p);
    setProgram(p.program ?? "");
    setBranch(p.branch ?? "");
    setCgpa(p.cgpa != null ? String(p.cgpa) : "");
    setYear(p.academic_year != null ? String(p.academic_year) : "");
    setLocation(p.preferred_location ?? "");
  };

  useEffect(() => {
    const c = new AbortController();
    api
      .getProfile(c.signal)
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
    const update: api.ProfileUpdate = {};
    if (program) update.program = program;
    if (branch) update.branch = branch;
    if (cgpa.trim() !== "") update.cgpa = Number(cgpa);
    if (year) update.academic_year = Number(year);
    if (location.trim()) update.preferred_location = location.trim();
    try {
      fill(await api.updateProfile(update));
      showToast("Profile saved", "Your matches use these details to check eligibility.", "success");
    } catch (err) {
      setError(describeError(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className={card} aria-label="Profile">
      <Heading
        title="Profile"
        hint="Used to check each role's CGPA and branch requirements. Self-reported: the system cannot verify it."
      />
      {profile && (
        <p className="text-xs text-[#605850]">
          {profile.full_name} · {profile.email} · profile {profile.profile_completion}% complete
        </p>
      )}
      {error && <Notice text={error} />}
      <form onSubmit={save} className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <label className="text-xs font-semibold text-[#605850]">
          Program
          <select className={`${input} mt-1`} value={program} onChange={(e) => setProgram(e.target.value)}>
            <option value="">Not set</option>
            {PROGRAMS.map((p) => (
              <option key={p}>{p}</option>
            ))}
          </select>
        </label>
        <label className="text-xs font-semibold text-[#605850]">
          Branch
          <select className={`${input} mt-1`} value={branch} onChange={(e) => setBranch(e.target.value)}>
            <option value="">Not set</option>
            {BRANCHES.map((b) => (
              <option key={b}>{b}</option>
            ))}
          </select>
        </label>
        <label className="text-xs font-semibold text-[#605850]">
          CGPA (0 to 10)
          <input className={`${input} mt-1`} type="number" step="0.01" min="0" max="10" value={cgpa} onChange={(e) => setCgpa(e.target.value)} />
        </label>
        <label className="text-xs font-semibold text-[#605850]">
          Academic year
          <select className={`${input} mt-1`} value={year} onChange={(e) => setYear(e.target.value)}>
            <option value="">Not set</option>
            {[1, 2, 3, 4, 5, 6].map((y) => (
              <option key={y} value={y}>
                Year {y}
              </option>
            ))}
          </select>
        </label>
        <label className="text-xs font-semibold text-[#605850] sm:col-span-2">
          Preferred location
          <input className={`${input} mt-1`} maxLength={120} value={location} onChange={(e) => setLocation(e.target.value)} />
        </label>
        <div className="sm:col-span-2">
          <button className={primaryBtn} disabled={busy}>
            {busy && <Loader2 className="w-4 h-4 animate-spin" aria-hidden />} Save profile
          </button>
        </div>
      </form>
    </section>
  );
}

// ---- skills ------------------------------------------------------------------------

function SkillsSection({ reloadKey, onChanged }: { reloadKey: number; onChanged: () => void }) {
  const { showToast } = useApp();
  const [skills, setSkills] = useState<SkillEntry[] | null>(null);
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const c = new AbortController();
    api
      .getSkills(c.signal)
      .then((r) => setSkills(r.skills))
      .catch((e: unknown) => {
        if (!c.signal.aborted) setError(describeError(e));
      });
    return () => c.abort();
  }, [reloadKey]);

  const run = async (action: () => Promise<{ skills: SkillEntry[] }>, done?: () => void) => {
    setBusy(true);
    setError(null);
    try {
      setSkills((await action()).skills);
      done?.();
      onChanged();
    } catch (err) {
      setError(describeError(err));
    } finally {
      setBusy(false);
    }
  };

  const add = (e: React.FormEvent) => {
    e.preventDefault();
    const names = text.split(",").map((s) => s.trim()).filter(Boolean);
    if (names.length === 0 || busy) return;
    void run(() => api.addSkills(names), () => {
      setText("");
      showToast("Skills added", `${names.length} skill(s) sent. Unknown names are rejected by the server.`, "success");
    });
  };

  const remove = (skill: SkillEntry) => {
    // PUT replaces the whole DECLARED set, so send every declared skill except this one.
    const keep = (skills ?? []).filter((s) => s.sources.declared && s.id !== skill.id).map((s) => s.name);
    void run(() => api.replaceSkills(keep));
  };

  return (
    <section className={card} aria-label="Skills">
      <Heading
        title="Skills"
        hint="Add skills you really have. Skills inferred from your courses or projects are shown but are not edited here."
      />
      {error && <Notice text={error} />}
      <form onSubmit={add} className="flex gap-2">
        <input
          aria-label="Skills to add, separated by commas"
          className={input}
          placeholder="e.g. Python, SQL, React"
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
        <button className={primaryBtn} disabled={busy || !text.trim()}>
          Add
        </button>
      </form>
      {skills === null && !error ? (
        <p className="text-sm text-[#605850]">Loading…</p>
      ) : skills && skills.length === 0 ? (
        <p className="text-sm text-[#605850]">No skills yet. Matches stay empty until you add some.</p>
      ) : (
        <ul className="flex flex-wrap gap-2">
          {skills?.map((s) => {
            const from = [
              s.sources.declared && "declared",
              s.sources.courses.length > 0 && `course: ${s.sources.courses.map((c) => c.code).join(", ")}`,
              s.sources.projects.length > 0 && "project",
              s.sources.certifications.length > 0 && "certification",
            ].filter(Boolean);
            return (
              <li key={s.id} className="flex items-center gap-1.5 rounded-lg border border-[#d8d0c8] bg-[#FAF8F5] pl-2.5 pr-1.5 py-1 text-xs">
                <span className="font-semibold text-[#2A2421]">{s.name}</span>
                <span className="text-[#9a9088]">{from.join(" · ")}</span>
                {s.sources.declared && (
                  <button
                    onClick={() => remove(s)}
                    disabled={busy}
                    aria-label={`Remove ${s.name}`}
                    className="p-0.5 rounded hover:bg-[#f2ece4] text-[#605850] disabled:opacity-50"
                  >
                    <X className="w-3.5 h-3.5" />
                  </button>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}

// ---- courses -----------------------------------------------------------------------

function CoursesSection({ onChanged }: { onChanged: () => void }) {
  const [courses, setCourses] = useState<CompletedCourse[] | null>(null);
  const [code, setCode] = useState("");
  const [grade, setGrade] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const c = new AbortController();
    api
      .getCourses(c.signal)
      .then((r) => setCourses(r.courses))
      .catch((e: unknown) => {
        if (!c.signal.aborted) setError(describeError(e));
      });
    return () => c.abort();
  }, []);

  const save = async (next: { code: string; grade?: string }[], done?: () => void) => {
    setBusy(true);
    setError(null);
    try {
      setCourses((await api.replaceCourses(next)).courses);
      done?.();
      onChanged();
    } catch (err) {
      setError(describeError(err));
    } finally {
      setBusy(false);
    }
  };

  const current = (courses ?? []).map((c) => (c.grade ? { code: c.code, grade: c.grade } : { code: c.code }));

  return (
    <section className={card} aria-label="Courses">
      <Heading
        title="Completed courses"
        hint="Courses you completed add the skills they teach. Self-reported. Course data in this prototype is demo data. Only course codes that exist in the system are accepted."
      />
      {error && <Notice text={error} />}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (!code.trim() || busy) return;
          void save([...current, grade ? { code: code.trim(), grade } : { code: code.trim() }], () => {
            setCode("");
            setGrade("");
          });
        }}
        className="flex flex-wrap gap-2"
      >
        <input aria-label="Course code" className={`${input} sm:w-56`} placeholder="Course code" maxLength={20} value={code} onChange={(e) => setCode(e.target.value)} />
        <select aria-label="Grade (optional)" className={`${input} w-40`} value={grade} onChange={(e) => setGrade(e.target.value)}>
          <option value="">Grade (optional)</option>
          {GRADES.map((g) => (
            <option key={g}>{g}</option>
          ))}
        </select>
        <button className={primaryBtn} disabled={busy || !code.trim()}>
          Add course
        </button>
      </form>
      {courses === null && !error ? (
        <p className="text-sm text-[#605850]">Loading…</p>
      ) : courses && courses.length === 0 ? (
        <p className="text-sm text-[#605850]">No courses added.</p>
      ) : (
        <ul className="divide-y divide-[#f2ece4]">
          {courses?.map((c) => (
            <li key={c.id} className="py-2 flex items-center justify-between gap-3 text-sm">
              <span className="min-w-0">
                <span className="font-semibold text-[#2A2421]">{c.code}</span>{" "}
                <span className="text-[#605850]">{c.name}</span>
                {c.is_demo && <span className="ml-2 text-[10px] font-bold text-[#c2652a]">DEMO</span>}
                {c.grade && <span className="ml-2 text-xs text-[#605850]">grade {c.grade}</span>}
              </span>
              <button
                className={ghostBtn}
                disabled={busy}
                onClick={() => void save(current.filter((x) => x.code.toLowerCase() !== c.code.toLowerCase()))}
              >
                <Trash2 className="w-3.5 h-3.5" aria-hidden /> Remove
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

// ---- resume + suggestions ----------------------------------------------------------

function ResumeSection({ onSkillsAdded }: { onSkillsAdded: () => void }) {
  const { showToast } = useApp();
  const [resume, setResume] = useState<ResumeInfo | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [suggestions, setSuggestions] = useState<SkillSuggestion[]>([]);
  const [note, setNote] = useState<string | null>(null);
  const [chosen, setChosen] = useState<Set<string>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (signal?: AbortSignal) => {
    try {
      const r = await api.getResume(signal);
      setResume(r.resume);
      const s = await api.getSkillSuggestions(signal);
      setSuggestions(s.suggestions);
      setNote(s.note);
    } catch (e) {
      if (signal?.aborted) return;
      if (e instanceof ApiError && e.status === 404) {
        setResume(null); // no resume uploaded yet: a normal state, not an error
        setSuggestions([]);
      } else {
        setError(describeError(e));
      }
    } finally {
      if (!signal?.aborted) setLoaded(true);
    }
  }, []);

  useEffect(() => {
    const c = new AbortController();
    void load(c.signal);
    return () => c.abort();
  }, [load]);

  const onFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = ""; // allow choosing the same file again
    if (!file) return;
    setError(null);
    // Quick checks for a friendly message. The server checks the real file content again.
    if (!/\.(pdf|docx)$/i.test(file.name)) return setError("Choose a PDF or a Word (.docx) file.");
    if (file.size > MAX_RESUME_BYTES) return setError("The file is larger than 4 MB.");
    setBusy(true);
    try {
      await api.uploadResume(file);
      setChosen(new Set());
      await load();
      showToast("Resume uploaded", "Review the suggested skills below. Nothing is added until you confirm.", "success");
    } catch (err) {
      setError(describeError(err));
    } finally {
      setBusy(false);
    }
  };

  const download = async () => {
    try {
      const blob = await api.downloadResume();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = resume?.filename ?? "resume";
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(describeError(err));
    }
  };

  const remove = async () => {
    if (!window.confirm("Delete your resume? You need one to apply to roles.")) return;
    setBusy(true);
    try {
      await api.deleteResume();
      setResume(null);
      setSuggestions([]);
      setChosen(new Set());
    } catch (err) {
      setError(describeError(err));
    } finally {
      setBusy(false);
    }
  };

  const addChosen = async () => {
    if (chosen.size === 0 || busy) return;
    setBusy(true);
    setError(null);
    try {
      await api.addSkills([...chosen]);
      setChosen(new Set());
      await load();
      onSkillsAdded();
      showToast("Skills added", "They now count toward your matches.", "success");
    } catch (err) {
      setError(describeError(err));
    } finally {
      setBusy(false);
    }
  };

  const toggle = (name: string) =>
    setChosen((prev) => {
      const next = new Set(prev);
      if (next.has(name)) next.delete(name);
      else next.add(name);
      return next;
    });

  const fresh = suggestions.filter((s) => !s.in_profile);
  const known = suggestions.filter((s) => s.in_profile);

  return (
    <section className={card} aria-label="Resume">
      <Heading
        title="Resume"
        hint="PDF or Word (.docx), up to 4 MB. It needs real text: scanned images are not read. Companies see it only after you apply."
      />
      {error && <Notice text={error} />}

      <label className={`${primaryBtn} w-fit cursor-pointer ${busy ? "opacity-50 pointer-events-none" : ""}`}>
        {busy ? <Loader2 className="w-4 h-4 animate-spin" aria-hidden /> : <Upload className="w-4 h-4" aria-hidden />}
        {resume ? "Replace resume" : "Upload resume"}
        <input type="file" accept=".pdf,.docx" className="sr-only" onChange={onFile} disabled={busy} />
      </label>

      {!loaded ? (
        <p className="text-sm text-[#605850]">Loading…</p>
      ) : resume ? (
        <div className="rounded-xl border border-[#d8d0c8] bg-[#FAF8F5] p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-sm">
              <span className="font-semibold text-[#2A2421]">{resume.filename}</span>{" "}
              <span className="text-xs text-[#605850]">
                · {(resume.size_bytes / 1024).toFixed(0)} KB · uploaded {new Date(resume.uploaded_at).toLocaleString("en-IN")}
              </span>
            </p>
            <div className="flex gap-2">
              <button className={ghostBtn} onClick={download}>
                <Download className="w-3.5 h-3.5" aria-hidden /> Download
              </button>
              <button className={ghostBtn} onClick={remove} disabled={busy}>
                <Trash2 className="w-3.5 h-3.5" aria-hidden /> Delete
              </button>
            </div>
          </div>
          <div>
            <p className="text-[11px] font-semibold text-[#605850] mb-1">
              Text we read from it ({resume.text_chars.toLocaleString("en-IN")} characters
              {resume.text_truncated ? ", truncated" : ""}). If this looks wrong, the file may not be readable.
            </p>
            {/* Plain text only: React escapes it, so resume content can never run as markup. */}
            <p className="text-xs text-[#605850] whitespace-pre-line break-words">{resume.text_preview || "(no text found)"}</p>
          </div>
        </div>
      ) : (
        <p className="text-sm text-[#605850]">No resume uploaded yet. You need one to apply.</p>
      )}

      {resume && (
        <div className="space-y-3">
          <h3 className="text-sm font-bold text-[#2A2421]">Skills mentioned in your resume</h3>
          <p className="text-xs text-[#605850]">{note ?? "Nothing is added to your profile until you confirm it."}</p>
          {fresh.length === 0 ? (
            <p className="text-sm text-[#605850]">No new skills found.</p>
          ) : (
            <ul className="space-y-1.5">
              {fresh.map((s) => (
                <li key={s.skill.id}>
                  <label className="flex items-center gap-2 text-sm cursor-pointer">
                    <input type="checkbox" checked={chosen.has(s.skill.name)} onChange={() => toggle(s.skill.name)} />
                    <span className="font-semibold text-[#2A2421]">{s.skill.name}</span>
                    <span className="text-xs text-[#605850]">
                      mentioned {s.mentions}× ({s.matched_terms.join(", ")})
                    </span>
                  </label>
                </li>
              ))}
            </ul>
          )}
          {fresh.length > 0 && (
            <button className={primaryBtn} onClick={addChosen} disabled={busy || chosen.size === 0}>
              Add {chosen.size || ""} selected to my skills
            </button>
          )}
          {known.length > 0 && (
            <p className="text-xs text-[#9a9088]">Already in your profile: {known.map((s) => s.skill.name).join(", ")}</p>
          )}
          <p className="text-[11px] text-[#9a9088]">
            A skill appearing in a resume is a claim, not proof. Only add what you can actually do.
          </p>
        </div>
      )}
      <ExternalResumeTool />
    </section>
  );
}

function ResumePageView() {
  // Courses and resume suggestions both change which skills are "in profile": reload the skills list.
  const [skillsKey, setSkillsKey] = useState(0);
  const bump = () => setSkillsKey((k) => k + 1);
  return (
    <div className="w-full bg-[#FAF8F5] pb-12">
      <div className="max-w-3xl mx-auto px-4 sm:px-6 pt-8 space-y-5">
        <div>
          <h1 className="text-2xl font-bold font-headline text-[#2A2421]">Resume &amp; Skills</h1>
          <p className="text-sm text-[#605850] mt-1">
            Everything here is self-reported and drives your matches. The system verifies none of it.
          </p>
        </div>
        <ProfileSection />
        <SkillsSection reloadKey={skillsKey} onChanged={() => undefined} />
        <CoursesSection onChanged={bump} />
        <ResumeSection onSkillsAdded={bump} />
      </div>
    </div>
  );
}

export default function ResumePage() {
  return (
    <RequireRole role="student">
      <ResumePageView />
    </RequireRole>
  );
}
