import { request } from "./client";
import type {
  AuthResponse,
  CompanyApplication,
  CompanyDecision,
  CompanyProfile,
  CompletedCourse,
  GapReport,
  MatchItem,
  Page,
  ResumeInfo,
  Role,
  RoleInput,
  SkillEntry,
  SkillSuggestion,
  StudentApplication,
  StudentProfile,
  Tier,
  User,
} from "./types";

export const login = (email: string, password: string) =>
  request<AuthResponse>("/api/auth/login", { method: "POST", body: { email, password }, auth: false });

export const registerStudent = (email: string, password: string, fullName: string) =>
  request<AuthResponse>("/api/auth/register/student", {
    method: "POST",
    body: { email, password, full_name: fullName },
    auth: false,
  });

export const registerCompany = (email: string, password: string, companyName: string) =>
  request<AuthResponse>("/api/auth/register/company", {
    method: "POST",
    body: { email, password, company_name: companyName },
    auth: false,
  });

export const getMe = (signal?: AbortSignal) => request<{ user: User }>("/api/auth/me", { signal });

// ---- student: matches and applications ----------------------------------------

export interface MatchQuery {
  page: number;
  perPage: number;
  tier?: Tier;
  eligibleOnly?: boolean;
}

export const getMatches = (q: MatchQuery, signal?: AbortSignal) =>
  request<Page<MatchItem>>("/api/students/me/matches", {
    signal,
    query: {
      page: q.page,
      per_page: q.perPage,
      tier: q.tier,
      eligible_only: q.eligibleOnly ? "true" : undefined,
    },
  });

export const listMyApplications = (signal?: AbortSignal) =>
  request<Page<StudentApplication>>("/api/students/me/applications", { signal, query: { page: 1, per_page: 50 } });

export const applyToRole = (roleId: number, note?: string) =>
  request<{ application: StudentApplication }>("/api/students/me/applications", {
    method: "POST",
    body: note ? { role_id: roleId, note } : { role_id: roleId },
  });

export const withdrawApplication = (applicationId: number) =>
  request<{ application: StudentApplication }>(`/api/students/me/applications/${applicationId}/withdraw`, {
    method: "POST",
  });

// ---- student: profile, skills, courses, resume ---------------------------------

export interface ProfileUpdate {
  program?: string;
  branch?: string;
  cgpa?: number;
  academic_year?: number;
  preferred_location?: string;
}

export async function getProfile(signal?: AbortSignal): Promise<StudentProfile> {
  // The profile may come back bare or wrapped as { student: ... }; accept both.
  const body = await request<Record<string, unknown>>("/api/students/me", { signal });
  return (body.student ?? body) as unknown as StudentProfile;
}

export async function updateProfile(update: ProfileUpdate): Promise<StudentProfile> {
  const body = await request<Record<string, unknown>>("/api/students/me", { method: "PATCH", body: update });
  return (body.student ?? body) as unknown as StudentProfile;
}

export const getSkills = (signal?: AbortSignal) =>
  request<{ skills: SkillEntry[] }>("/api/students/me/skills", { signal });

/** Replaces the WHOLE declared set. Skills that come only from courses/projects are not part of it. */
export const replaceSkills = (names: string[]) =>
  request<{ skills: SkillEntry[] }>("/api/students/me/skills", { method: "PUT", body: { skills: names } });

/** Adds to the declared set without touching the others. */
export const addSkills = (names: string[]) =>
  request<{ skills: SkillEntry[] }>("/api/students/me/skills", { method: "POST", body: { skills: names } });

export const getCourses = (signal?: AbortSignal) =>
  request<{ courses: CompletedCourse[] }>("/api/students/me/courses", { signal });

export const replaceCourses = (courses: { code: string; grade?: string }[]) =>
  request<{ courses: CompletedCourse[] }>("/api/students/me/courses", { method: "PUT", body: { courses } });

export const getResume = (signal?: AbortSignal) =>
  request<{ resume: ResumeInfo }>("/api/students/me/resume", { signal });

export function uploadResume(file: File) {
  const form = new FormData();
  form.append("file", file); // the backend requires the field to be named "file"
  return request<{ resume: ResumeInfo }>("/api/students/me/resume", { method: "PUT", body: form });
}

export const deleteResume = () => request<void>("/api/students/me/resume", { method: "DELETE" });

export const downloadResume = () =>
  request<Blob>("/api/students/me/resume/file", { responseType: "blob" });

export const getSkillSuggestions = (signal?: AbortSignal) =>
  request<{ suggestions: SkillSuggestion[]; note: string }>("/api/students/me/resume/skills", { signal });

export const getGapReport = (roleId: number, signal?: AbortSignal) =>
  request<GapReport>(`/api/students/me/matches/${roleId}/gap`, { signal });

// ---- company: profile, roles, applicants ---------------------------------------

export async function getCompany(signal?: AbortSignal): Promise<CompanyProfile> {
  const body = await request<Record<string, unknown>>("/api/company/me", { signal });
  return (body.company ?? body) as unknown as CompanyProfile;
}

export interface CompanyUpdate {
  name?: string;
  description?: string | null;
  website?: string | null;
  location?: string | null;
}

export async function updateCompany(update: CompanyUpdate): Promise<CompanyProfile> {
  const body = await request<Record<string, unknown>>("/api/company/me", { method: "PATCH", body: update });
  return (body.company ?? body) as unknown as CompanyProfile;
}

export const listCompanyRoles = (signal?: AbortSignal) =>
  request<Page<Role>>("/api/company/roles", { signal, query: { page: 1, per_page: 50 } });

export const createRole = (role: RoleInput) =>
  request<{ role: Role }>("/api/company/roles", { method: "POST", body: role });

/** PUT replaces the whole role, so always send every field. */
export const updateRole = (id: number, role: RoleInput) =>
  request<{ role: Role }>(`/api/company/roles/${id}`, { method: "PUT", body: role });

export const deleteRole = (id: number) => request<void>(`/api/company/roles/${id}`, { method: "DELETE" });

export const listApplicants = (
  roleId: number,
  q: { page: number; perPage: number; status?: string },
  signal?: AbortSignal,
) =>
  request<Page<CompanyApplication>>(`/api/company/roles/${roleId}/applications`, {
    signal,
    query: { page: q.page, per_page: q.perPage, status: q.status },
  });

export const setApplicationStatus = (applicationId: number, status: CompanyDecision) =>
  request<unknown>(`/api/company/applications/${applicationId}`, { method: "PATCH", body: { status } });

export const downloadApplicantResume = (applicationId: number) =>
  request<Blob>(`/api/company/applications/${applicationId}/resume`, { responseType: "blob" });
