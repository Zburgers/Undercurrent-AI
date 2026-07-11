"use client";

import React, { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";

export default function IntakePage() {
  const router = useRouter();
  const [url, setUrl] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const job = await api.createVideo(url);
      router.push(`/jobs/${job.job_id}`);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to create the job.");
    } finally { setSubmitting(false); }
  }

  return <main className="intake"><header className="brand"><span className="mark">U</span><span>UnderCurrent <b>AI</b></span><span className="local">LOCAL INTELLIGENCE</span></header><section className="intake-body"><p className="eyebrow">ONE VIDEO / MULTIMODAL RESEARCH</p><h1>Trace the ideas beneath a video.</h1><p className="lede">Paste a YouTube link to build a timestamped map of concepts, visuals, and audience signals.</p><form onSubmit={submit} className="url-form"><label htmlFor="video-url">YouTube URL</label><div><input id="video-url" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://www.youtube.com/watch?v=..." type="url" required /><button disabled={submitting}>{submitting ? "Starting" : "Analyze"}</button></div>{error && <p className="error">{error}</p>}</form><div className="capabilities"><span>Transcript evidence</span><span>Visual moments</span><span>Comment intelligence</span><span>Semantic graph</span></div></section><footer>Local-first processing. Evidence stays timestamp-grounded.</footer></main>;
}
