"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { api, Job } from "@/lib/api";

export default function JobPage() {
  const { jobId } = useParams<{ jobId: string }>();
  const router = useRouter();
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { let timer: ReturnType<typeof setTimeout>; const load = async () => { try { const next = await api.job(jobId); setJob(next); if (next.status === "ready" || next.status === "partial_ready") { router.replace(`/dashboard/${next.video_id}`); return; } if (next.status === "failed") return; timer = setTimeout(load, 500); } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not load job."); } }; load(); return () => clearTimeout(timer); }, [jobId, router]);
  const completed = job?.steps.filter((step) => step.status === "complete").length ?? 0;
  return <main className="job-page"><header className="brand"><span className="mark">U</span><span>UnderCurrent <b>AI</b></span></header><section className="job-card"><p className="eyebrow">INGESTION JOB</p><h1>{job?.status === "failed" ? "Processing stopped" : "Building video intelligence"}</h1><div className="progress"><i style={{ width: `${job?.progress_percent ?? 5}%` }} /></div><p className="progress-label">{job?.current_step?.replaceAll("_", " ") ?? "queued"} <span>{job?.progress_percent ?? 0}%</span></p>{error && <p className="error">{error}</p>}{job?.error_message && <p className="error">{job.error_message}</p>}<ol>{job?.steps.map((step) => <li key={step.step_name} className={step.status}>{step.step_name.replaceAll("_", " ")}<small>{step.status}</small></li>)}</ol><p className="job-note">{completed} of {job?.steps.length ?? 11} evidence stages complete</p></section></main>;
}
