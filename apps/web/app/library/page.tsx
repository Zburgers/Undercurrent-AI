"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { api, timecode, type Video } from "@/lib/api";

export default function LibraryPage() {
  const [videos, setVideos] = useState<Video[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    api.videos().then(setVideos).catch((caught) => setError(caught instanceof Error ? caught.message : "Could not load library."));
  }, []);
  return <main className="job-page"><header className="brand"><Link href="/" className="brand"><span className="mark">U</span><span>UnderCurrent <b>AI</b></span></Link></header><section className="job-card"><p className="eyebrow">LOCAL LIBRARY</p><h1>Processed videos</h1>{error && <p className="error">{error}</p>}{videos.length ? <ol>{videos.map((video) => <li key={video.id} className={video.status}><Link href={`/dashboard/${video.id}`}>{video.title ?? "Untitled video"}</Link><small>{video.channel_name ?? "Unknown channel"} / {timecode(video.duration_seconds)} / {video.status}</small></li>)}</ol> : <p>No videos have been submitted yet.</p>}</section></main>;
}
