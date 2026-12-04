/**
 * Typed API client.
 *
 * All calls go through `apiFetch` which reads NEXT_PUBLIC_API_URL and
 * attaches the correct Content-Type headers.  No secrets are hard-coded.
 */

import type {
  AgentRun,
  Document,
  EligibilityResult,
  MatchResult,
  Profile,
  ProfileCreate,
  ProfileUpdate,
  RunStatus,
  SSEEvent,
  Scholarship,
  WorkflowMemory,
} from "./types";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// ─── Core fetch wrapper ────────────────────────────────────────────────────────

async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const url = `${BASE}${path}`;
  const res = await fetch(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });

  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      detail = body?.detail ?? JSON.stringify(body);
    } catch {
      // ignore parse errors
    }
    throw new Error(detail);
  }

  // 204 No Content — nothing to parse
  if (res.status === 204) return undefined as unknown as T;

  return res.json() as Promise<T>;
}

// ─── Health ───────────────────────────────────────────────────────────────────

export async function checkHealth(): Promise<{ status: string; service: string }> {
  return apiFetch("/health");
}

// ─── Profiles ─────────────────────────────────────────────────────────────────

export async function createProfile(data: ProfileCreate): Promise<Profile> {
  return apiFetch("/profiles", { method: "POST", body: JSON.stringify(data) });
}

export async function listProfiles(): Promise<Profile[]> {
  return apiFetch("/profiles");
}

export async function getProfile(id: string): Promise<Profile> {
  return apiFetch(`/profiles/${id}`);
}

export async function updateProfile(id: string, data: ProfileUpdate): Promise<Profile> {
  return apiFetch(`/profiles/${id}`, { method: "PUT", body: JSON.stringify(data) });
}

export async function deleteProfile(id: string): Promise<void> {
  return apiFetch(`/profiles/${id}`, { method: "DELETE" });
}

// ─── Documents ────────────────────────────────────────────────────────────────

export async function uploadDocument(
  profileId: string,
  file: File,
  docType: string = "other"
): Promise<Document> {
  const form = new FormData();
  form.append("file", file);
  form.append("doc_type", docType);

  const res = await fetch(`${BASE}/profiles/${profileId}/documents`, {
    method: "POST",
    body: form,
    // Do NOT set Content-Type — browser sets multipart boundary automatically
  });

  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body?.detail ?? `HTTP ${res.status}`);
  }
  return res.json();
}

export async function listDocuments(profileId: string): Promise<Document[]> {
  return apiFetch(`/profiles/${profileId}/documents`);
}

// ─── Scholarships ─────────────────────────────────────────────────────────────

export async function listScholarships(params?: {
  education_level?: string;
  category?: string;
  state?: string;
  search?: string;
  include_demo?: boolean;
}): Promise<Scholarship[]> {
  const qs = new URLSearchParams();
  if (params?.education_level) qs.set("education_level", params.education_level);
  if (params?.category) qs.set("category", params.category);
  if (params?.state) qs.set("state", params.state);
  if (params?.search) qs.set("search", params.search);
  if (params?.include_demo === false) qs.set("include_demo", "false");
  const query = qs.toString() ? `?${qs}` : "";
  return apiFetch(`/scholarships${query}`);
}

export async function getScholarship(id: string): Promise<Scholarship> {
  return apiFetch(`/scholarships/${id}`);
}

export async function getEligibleScholarships(profileId: string): Promise<EligibilityResult[]> {
  return apiFetch(`/scholarships/eligible/${profileId}`);
}

export async function matchScholarships(profileId: string): Promise<MatchResult[]> {
  return apiFetch("/scholarships/match", {
    method: "POST",
    body: JSON.stringify({ profile_id: profileId }),
  });
}

// ─── Runs ─────────────────────────────────────────────────────────────────────

export async function createRun(profileId: string, scholarshipId: string): Promise<{ id: string; status: RunStatus }> {
  return apiFetch("/runs", {
    method: "POST",
    body: JSON.stringify({ profile_id: profileId, scholarship_id: scholarshipId }),
  });
}

export async function listRuns(): Promise<AgentRun[]> {
  return apiFetch("/runs");
}

export async function getRun(runId: string): Promise<AgentRun> {
  return apiFetch(`/runs/${runId}`);
}

export async function approveRun(runId: string): Promise<void> {
  return apiFetch(`/runs/${runId}/approve`, { method: "POST" });
}

export async function cancelRun(runId: string): Promise<void> {
  return apiFetch(`/runs/${runId}/cancel`, { method: "POST" });
}

/**
 * Connect to the SSE stream for a run.
 * Returns a cleanup function — call it to close the connection.
 */
export function createSSEConnection(
  runId: string,
  onEvent: (event: SSEEvent) => void,
  onError?: (err: Event) => void
): () => void {
  const url = `${BASE}/runs/${runId}/stream`;
  const source = new EventSource(url);

  source.onmessage = (e) => {
    try {
      const payload = JSON.parse(e.data) as SSEEvent;
      onEvent(payload);
    } catch {
      // ignore malformed events
    }
  };

  if (onError) source.onerror = onError;

  return () => source.close();
}

// ─── Workflows ────────────────────────────────────────────────────────────────

export async function listWorkflows(domain?: string): Promise<WorkflowMemory[]> {
  const query = domain ? `?domain=${encodeURIComponent(domain)}` : "";
  return apiFetch(`/workflows${query}`);
}

export async function deleteWorkflow(id: string): Promise<void> {
  return apiFetch(`/workflows/${id}`, { method: "DELETE" });
}
