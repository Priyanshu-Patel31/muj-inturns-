// Shapes returned by the Flask API. Kept next to the client so a backend change shows up here first.

export type UserRole = "student" | "company" | "admin";

export interface User {
  id: number;
  email: string;
  role: UserRole;
}

export interface AuthResponse {
  user: User;
  access_token: string;
  token_type: "Bearer";
  expires_in: number;
}

export interface Company {
  id: number;
  name: string;
  description: string | null;
  website: string | null;
  location: string | null;
}

export interface RoleSkill {
  id: number;
  name: string;
  is_core: boolean;
}

export interface Role {
  id: number;
  title: string;
  description: string;
  location: string | null;
  stipend_per_month: number | null;
  duration_weeks: number | null;
  min_cgpa: number | null;
  required_branch: string | null;
  is_active: boolean;
  created_at: string;
  company: Company;
  skills: RoleSkill[];
}

export type Tier = 1 | 2 | 3;
export type RequirementStatus = "met" | "not_met" | "unknown" | "not_required";

export interface Ranking {
  score: number;
  components: { skill: number; text: number | null; courses: number; projects: number };
  weights: { skill: number; text: number; courses: number; projects: number };
  has_resume: boolean;
  text_similarity: number | null;
  top_terms: string[];
}

export interface Match {
  score: number; // the primary metric; it decides the tier
  metric: "cosine" | "coverage";
  cosine: number;
  coverage: number;
  tier: Tier;
  tier_label: string;
  matched_skills: { core: string[]; secondary: string[] };
  missing_skills: { core: string[]; secondary: string[] };
  course_linked_matched: string[];
  eligibility: { cgpa: RequirementStatus; branch: RequirementStatus; eligible: boolean };
  scoring_version: string;
  ranking: Ranking;
}

export interface MatchItem {
  role: Role;
  match: Match;
}

export interface Page<T> {
  items: T[];
  page: number;
  per_page: number;
  total: number;
}

export interface ApiErrorBody {
  error: { code: string; message: string; request_id?: string | null; details?: unknown };
}

export type ApplicationStatus = "applied" | "shortlisted" | "accepted" | "rejected" | "withdrawn";

/** A student's own application. `match` is the frozen copy taken when they applied (never recomputed). */
export interface StudentApplication {
  id: number;
  status: ApplicationStatus;
  note: string | null;
  applied_at: string;
  status_changed_at: string;
  match: Partial<Match> | null;
  role: Role;
  allowed_actions: string[];
}

// ---- profile, skills, courses, resume, gap report --------------------------------

export interface StudentProfile {
  id: number;
  email: string;
  full_name: string;
  program: string | null;
  branch: string | null;
  cgpa: number | null;
  academic_year: number | null;
  preferred_location: string | null;
  profile_completion: number;
}

export interface SkillEntry {
  id: number;
  name: string;
  category: string | null;
  /** Where the skill comes from. "declared" is the only part the student edits directly. */
  sources: {
    declared: boolean;
    courses: { code: string; name: string; topic: string | null }[];
    projects: string[];
    certifications: string[];
  };
}

export interface CompletedCourse {
  id: number;
  code: string;
  name: string;
  is_demo: boolean;
  grade: string | null;
}

export interface ResumeInfo {
  filename: string;
  content_type: string;
  size_bytes: number;
  uploaded_at: string;
  text_chars: number;
  text_truncated: boolean;
  text_preview: string;
}

export interface SkillSuggestion {
  skill: { id: number; name: string };
  mentions: number;
  matched_terms: string[];
  in_profile: boolean;
}

export interface GapStep {
  order: number;
  skill: { id: number; name: string };
  is_core: boolean;
  score_gain: number;
  score_after: number;
  tier_after: Tier;
  university_courses: { code: string; name: string; topic: string | null; is_demo: boolean }[];
  resources: { title: string; provider: string | null; url: string | null; estimated_hours: number | null; is_demo: boolean }[];
}

export interface GapReport {
  role: { id: number; title: string; company: string };
  current: { score: number; metric: string; cosine: number; coverage: number; tier: Tier; tier_label: string };
  next_tier: { tier: Tier; after_steps: number } | null;
  steps: GapStep[];
  data_notice: string | null;
}

// ---- company side ------------------------------------------------------------------

export interface CompanyProfile {
  id: number;
  email: string;
  name: string;
  description: string | null;
  website: string | null;
  location: string | null;
  profile_completion: number;
}

export interface RoleInput {
  title: string;
  description: string;
  location: string | null;
  stipend_per_month: number | null;
  duration_weeks: number | null;
  min_cgpa: number | null;
  required_branch: string | null;
  is_active: boolean;
  skills: { name: string; is_core: boolean }[];
}

export type CompanyDecision = "shortlisted" | "accepted" | "rejected";

/** What a company may see about an applicant. There is deliberately no email. */
export interface CompanyApplication {
  id: number;
  status: ApplicationStatus;
  note: string | null;
  applied_at: string;
  status_changed_at: string;
  match: Partial<Match> | null; // frozen at the moment the student applied
  role: { id: number; title: string };
  student: {
    full_name: string;
    program: string | null;
    branch: string | null;
    cgpa: number | null;
    academic_year: number | null;
  };
  resume: { available: boolean; changed_since_applied: boolean };
  allowed_statuses: CompanyDecision[];
}
