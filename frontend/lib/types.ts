// ─── Shared TypeScript types (mirror backend Pydantic schemas) ────────────────

export type GenderType = "male" | "female" | "other" | "prefer_not_to_say";
export type CategoryType = "general" | "obc" | "obc_ncl" | "sc" | "st" | "ews" | "minority" | "other";
export type EducationLevelType = "10th" | "12th" | "diploma" | "ug" | "pg" | "phd" | "other";
export type DegreeType = "bachelor" | "master" | "phd" | "diploma" | "other";
export type CollegeType = "government" | "private" | "aided" | "deemed" | "central" | "other";

export interface Profile {
  id: string;
  created_at: string;
  updated_at: string;

  // Personal
  full_name: string | null;
  dob: string | null;
  gender: GenderType | null;
  nationality: string | null;
  domicile_state: string | null;
  state: string | null;
  district: string | null;
  phone: string | null;
  email: string | null;

  // Social / category
  category: CategoryType | null;
  religion: string | null;
  is_differently_abled: boolean | null;

  // Academic
  education_level: EducationLevelType | null;
  college_name: string | null;
  college_type: CollegeType | null;
  university: string | null;
  course: string | null;
  branch: string | null;
  current_year: number | null;
  total_years: number | null;
  percentage: number | null;
  cgpa: number | null;
  gpa: number | null;
  twelfth_percentage: number | null;
  tenth_percentage: number | null;
  field: string | null;
  degree: DegreeType | null;

  // Financial
  annual_income: number | null;

  // Miscellaneous
  languages: string[] | null;
  activities: string[] | null;
  essays: Record<string, string> | null;
  financial: Record<string, unknown> | null;
}

export type ProfileCreate = Omit<Profile, "id" | "created_at" | "updated_at">;
export type ProfileUpdate = Partial<ProfileCreate>;

export interface Document {
  id: string;
  profile_id: string;
  name: string;
  doc_type: "transcript" | "recommendation" | "essay" | "other";
  file_path: string;
  mime_type: string | null;
  size_bytes: number | null;
  created_at: string;
}

export interface ScholarshipCriteria {
  gpa_min?: number;
  degree?: string;
  nationality?: string;
  field?: string;
  languages?: string[];
  income_max?: number;
  [key: string]: unknown;
}

export interface Scholarship {
  id: string;
  created_at: string;
  name: string;
  provider: string | null;
  description: string | null;
  website_url: string | null;
  application_url: string | null;
  source_url: string | null;
  amount: string | null;
  amount_value: number | null;
  currency: string | null;
  deadline: string | null;
  is_recurring: boolean;
  // Education
  min_education_level: string | null;
  eligible_education_levels: string[];
  eligible_courses: string[];
  eligible_branches: string[];
  // Scores
  min_percentage: number | null;
  min_cgpa: number | null;
  min_twelfth_percentage: number | null;
  min_tenth_percentage: number | null;
  // Demographics
  eligible_states: string[];
  eligible_categories: string[];
  eligible_genders: string[];
  eligible_nationality: string | null;
  for_differently_abled: boolean | null;
  // Financial
  max_annual_income: number | null;
  min_annual_income: number | null;
  // Docs
  required_documents: string[];
  additional_rules: string | null;
  is_demo: boolean;
  // legacy compat
  criteria?: ScholarshipCriteria | null;
  // legacy field aliases used by old code
  url?: string | null;
}

export interface EligibilityCriterion {
  criterion: string;
  detail: string;
}

export interface MissingField {
  field: string;
  criterion: string;
}

export interface EligibilityResult {
  scholarship: Scholarship;
  eligible: boolean;
  match_score: number;
  matched_criteria: EligibilityCriterion[];
  failed_criteria: EligibilityCriterion[];
  missing_information: MissingField[];
}

export interface MatchResult {
  scholarship: Scholarship;
  score: number;
  explanation: string;
}

// ─── Agent Runs ───────────────────────────────────────────────────────────────

export type RunStatus =
  | "CREATED"
  | "EXPLORING"
  | "FILLING"
  | "AWAITING_APPROVAL"
  | "SUBMITTING"
  | "COMPLETED"
  | "FAILED"
  | "CANCELLED"
  | "RECOVERING";

export type StepStatus = "RUNNING" | "SUCCESS" | "FAILED" | "SKIPPED";

export interface RunStep {
  id: string;
  run_id: string;
  step_name: string;
  status: StepStatus;
  detail: unknown | null;
  snapshot: string | null;
  created_at: string;
}

export interface SubmissionEvidence {
  id: string;
  run_id: string;
  confirmation: string | null;
  screenshot_path: string | null;
  captured_at: string;
}

export interface AgentRun {
  id: string;
  profile_id: string;
  scholarship_id: string;
  status: RunStatus;
  started_at: string;
  completed_at: string | null;
  error: string | null;
  steps: RunStep[];
  evidence: SubmissionEvidence[];
}

// ─── SSE event payloads ───────────────────────────────────────────────────────

export type SSEEvent =
  | { type: "connected"; run_id: string }
  | { type: "step"; id: string; step_name: string; status: StepStatus; detail: unknown; created_at: string }
  | { type: "awaiting_approval"; run_id: string; snapshot?: unknown }
  | { type: "completed"; run_id: string; evidence?: unknown }
  | { type: "failed"; run_id: string }
  | { type: "cancelled"; run_id: string };

// ─── Workflow memories ────────────────────────────────────────────────────────

export interface WorkflowStep {
  step_id: string;
  type: "navigate" | "click" | "fill" | "select" | "upload" | "wait" | "verify";
  selector_hint: string | null;
  value: string | null;
  field_key: string | null;
  description: string;
}

export interface WorkflowMemory {
  id: string;
  domain: string;
  scholarship_id: string | null;
  version: number;
  steps: WorkflowStep[] | null;
  created_at: string;
  updated_at: string;
}
