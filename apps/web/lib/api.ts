const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Job = { id: string; video_id: string; status: string; current_step: string | null; progress_percent: number; error_message: string | null; steps: { step_name: string; status: string; attempt_count: number }[] };
export type Video = { id: string; title: string | null; channel_name: string | null; duration_seconds: number | null; thumbnail_url: string | null; status: string };
export type Transcript = { id: string; start_time: number; end_time: number; text: string };
export type Keyframe = { id: string; timestamp_seconds: number; frame_path: string };
export type Comment = { id: string; text: string; author_name: string | null; like_count: number; intent_label: string | null; assigned_timestamp_seconds: number | null };
export type Graph = { nodes: { id: string; type: string; label: string; summary: string | null; start_time: number | null; importance_score: number; x: number | null; y: number | null; source_ids: string[] | null }[]; edges: { id: string; source: string; target: string; type: string; weight: number }[] };
export type Report = { id: string; report_type: string; title: string; body_markdown: string; created_at: string };

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, { ...init, headers: { "Content-Type": "application/json", ...init?.headers }, cache: "no-store" });
  if (!response.ok) throw new Error((await response.json().catch(() => null))?.detail ?? "Request failed");
  return response.json() as Promise<T>;
}

export const api = {
  videos: () => request<Video[]>("/api/videos"),
  createVideo: (url: string) => request<{ video_id: string; job_id: string; status: string }>("/api/videos", { method: "POST", body: JSON.stringify({ url }) }),
  job: (id: string) => request<Job>(`/api/jobs/${id}`),
  video: (id: string) => request<Video>(`/api/videos/${id}`),
  transcript: (id: string) => request<Transcript[]>(`/api/videos/${id}/transcript`),
  keyframes: (id: string) => request<Keyframe[]>(`/api/videos/${id}/keyframes`),
  comments: (id: string) => request<Comment[]>(`/api/videos/${id}/comments`),
  graph: (id: string) => request<Graph>(`/api/videos/${id}/graph`),
  reports: (id: string) => request<{ reports: Report[] }>(`/api/videos/${id}/reports`),
  generateReport: (id: string, reportType = "summary") => request<Report>(`/api/videos/${id}/reports`, { method: "POST", body: JSON.stringify({ report_type: reportType }) }),
  ask: (id: string, query: string) => request<{ answer_markdown: string; evidence: { source_type: string; source_id: string; start_time: number | null; end_time: number | null; text: string; score: number }[] }>(`/api/videos/${id}/ask`, { method: "POST", body: JSON.stringify({ query, mode: "auto" }) }),
  exportMarkdown: (id: string) => request<{ markdown: string }>(`/api/videos/${id}/exports/markdown`, { method: "POST" }),
};

export function timecode(seconds: number | null): string {
  const value = Math.max(0, Math.floor(seconds ?? 0));
  return `${Math.floor(value / 60)}:${String(value % 60).padStart(2, "0")}`;
}
