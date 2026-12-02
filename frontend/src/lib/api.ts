export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type UserRole =
  | "RECRUITER"
  | "HIRING_MANAGER"
  | "HR_ADMIN"
  | "IT_ADMIN"
  | "EMPLOYEE";

export type JobStatus = "OPEN" | "CLOSED";

export type CandidateStage =
  | "APPLIED"
  | "SCREENED"
  | "INTERVIEWING"
  | "OFFERED"
  | "HIRED"
  | "REJECTED";

export type LifecycleStage =
  | "PREBOARDING"
  | "ACTIVE"
  | "OFFBOARDING"
  | "EXITED";

export type TaskOwnerTeam = "HR" | "IT" | "MANAGER";
export type TaskStatus = "PENDING" | "IN_PROGRESS" | "COMPLETED";

export type AssetItemType =
  | "HARDWARE"
  | "SAAS_LICENSE"
  | "CLOUD_IAM"
  | "REPO_ACCESS";
export type PrivilegeLevel = "STANDARD" | "ADMIN";
export type AssetStatus = "REQUESTED" | "PROVISIONED" | "REVOKED";

export type PolicyCategory = "LEAVE" | "PAYROLL" | "IT_SECURITY" | "EXPENSES";

export interface User {
  id: string;
  name: string;
  email: string;
  role: UserRole;
  department: string;
}

export interface Job {
  id: string;
  title: string;
  department: string;
  seniority: string;
  description: string;
  required_skills: string[];
  jd_embedding?: number[] | null;
  status: JobStatus;
  created_at: string;
}

export interface MatchExplanation {
  matched_skills?: string[];
  missing_skills?: string[];
  rationale?: string;
}

export interface Candidate {
  id: string;
  job_id: string;
  name: string;
  email: string;
  resume_text: string;
  parsed_skills: string[];
  resume_embedding?: number[] | null;
  match_score: number;
  match_explanation: MatchExplanation;
  stage: CandidateStage;
  created_at: string;
}

export interface InterviewScorecard {
  id: string;
  candidate_id: string;
  interviewer_name: string;
  round_name: string;
  technical_score: number;
  communication_score: number;
  culture_score: number;
  feedback_text: string;
  ai_flag: string | null;
  created_at: string;
}

export interface Employee {
  id: string;
  candidate_id: string | null;
  employee_code: string;
  name: string;
  email: string;
  department: string;
  role_title: string;
  seniority: string;
  is_remote: boolean;
  start_date: string;
  exit_date: string | null;
  lifecycle_stage: LifecycleStage;
  day1_risk_score: number;
  day1_shap_reasons: Record<string, unknown>;
  exit_risk_score: number;
  exit_risk_reasons: Record<string, unknown>;
}

export interface OnboardingTask {
  id: string;
  employee_id: string;
  owner_team: TaskOwnerTeam;
  title: string;
  status: TaskStatus;
  due_date: string;
  sla_breached: boolean;
}

export interface AssetAndAccess {
  id: string;
  employee_id: string;
  item_type: AssetItemType;
  item_name: string;
  privilege_level: PrivilegeLevel;
  status: AssetStatus;
}

export interface PolicyDocumentChunk {
  id: string;
  doc_title: string;
  category: PolicyCategory;
  chunk_text: string;
  embedding?: number[] | null;
}

export interface HealthResponse {
  status: string;
  service: string;
}

export interface ModulePingResponse {
  module: string;
  status: string;
}

export interface SeedResponse {
  status: string;
  newly_inserted: Record<string, number>;
  totals: Record<string, number>;
}

export interface GraphOverview {
  open_jobs: number;
  candidates: number;
  interview_scorecards: number;
  employees_preboarding: number;
  employees_active: number;
  employees_offboarding: number;
  pending_onboarding_tasks: number;
  active_assets_and_access: number;
  policy_chunks: number;
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });

  if (!response.ok) {
    throw new Error(`API error ${response.status} on ${path}`);
  }

  return (await response.json()) as T;
}

export async function checkHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>("/health");
}

export async function seedDemoData(): Promise<SeedResponse> {
  return apiFetch<SeedResponse>("/api/seed", { method: "POST" });
}

export async function getOverview(): Promise<GraphOverview> {
  return apiFetch<GraphOverview>("/api/overview");
}

export async function pingModule(
  moduleId: "m1" | "m2" | "m3" | "m4" | "m5"
): Promise<ModulePingResponse> {
  return apiFetch<ModulePingResponse>(`/api/v1/${moduleId}/ping`);
}
