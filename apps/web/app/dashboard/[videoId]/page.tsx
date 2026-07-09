"use client";

import { useEffect, useMemo, useState } from "react";
import { useParams } from "next/navigation";
import { Background, Controls, ReactFlow, type Edge, type Node } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { api, Comment, Graph, Keyframe, Transcript, Video, timecode } from "@/lib/api";

type Evidence = { source_type: string; source_id: string; start_time: number | null; end_time: number | null; text: string; score: number };

export default function DashboardPage() {
  const { videoId } = useParams<{ videoId: string }>();
  const [video, setVideo] = useState<Video | null>(null);
  const [transcript, setTranscript] = useState<Transcript[]>([]);
  const [keyframes, setKeyframes] = useState<Keyframe[]>([]);
  const [comments, setComments] = useState<Comment[]>([]);
  const [graph, setGraph] = useState<Graph>({ nodes: [], edges: [] });
  const [selected, setSelected] = useState<Graph["nodes"][number] | null>(null);
  const [currentTime, setCurrentTime] = useState(0);
  const [query, setQuery] = useState("What are the most useful ideas in this video?");
  const [answer, setAnswer] = useState<string>("");
  const [evidence, setEvidence] = useState<Evidence[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => { Promise.all([api.video(videoId), api.transcript(videoId), api.keyframes(videoId), api.comments(videoId), api.graph(videoId)]).then(([nextVideo, nextTranscript, nextFrames, nextComments, nextGraph]) => { setVideo(nextVideo); setTranscript(nextTranscript); setKeyframes(nextFrames); setComments(nextComments); setGraph(nextGraph); }).finally(() => setLoading(false)); }, [videoId]);

  const flowNodes: Node[] = useMemo(() => graph.nodes.map((node) => ({ id: node.id, position: { x: (node.x ?? 0) + 260, y: (node.y ?? 0) + 180 }, data: { label: <div className={`flow-label ${node.type}`}><small>{node.type.replaceAll("_", " ")}</small><strong>{node.label}</strong></div> }, type: "default" })), [graph]);
  const flowEdges: Edge[] = useMemo(() => graph.edges.map((edge) => ({ id: edge.id, source: edge.source, target: edge.target, label: edge.type.replaceAll("_", " "), animated: false })), [graph]);

  function jump(seconds: number | null) { setCurrentTime(seconds ?? 0); }
  async function ask() { const result = await api.ask(videoId, query); setAnswer(result.answer_markdown); setEvidence(result.evidence); }
  async function exportMarkdown() { const result = await api.exportMarkdown(videoId); const blob = new Blob([result.markdown], { type: "text/markdown" }); const url = URL.createObjectURL(blob); const anchor = document.createElement("a"); anchor.href = url; anchor.download = "undercurrent-analysis.md"; anchor.click(); URL.revokeObjectURL(url); }

  if (loading) return <main className="loading">Loading video intelligence...</main>;
  return <main className="dashboard"><header className="dash-header"><a href="/" className="brand"><span className="mark">U</span><span>UnderCurrent <b>AI</b></span></a><div className="video-heading"><span className="status-dot" /> <div><strong>{video?.title ?? "Processing video"}</strong><small>{video?.channel_name} / {timecode(video?.duration_seconds ?? 0)}</small></div></div><button className="export" onClick={exportMarkdown}>Export markdown</button></header><section className="workspace"><aside className="video-pane"><div className="player"><div className="player-top"><span>VIDEO</span><span>{timecode(currentTime)}</span></div><div className="play-symbol">&#9654;</div><p>Synced playback position</p></div><div className="timeline"><div className="timeline-line"><i style={{ left: `${Math.min(currentTime / Math.max(video?.duration_seconds ?? 1, 1) * 100, 100)}%` }} /></div>{transcript.map((segment) => <button key={segment.id} onClick={() => jump(segment.start_time)} className={currentTime >= segment.start_time && currentTime < segment.end_time ? "active" : ""}><time>{timecode(segment.start_time)}</time><span>{segment.text}</span></button>)}</div><div className="frame-strip"><div className="section-label">KEY VISUALS</div>{keyframes.map((frame, index) => <button key={frame.id} onClick={() => jump(frame.timestamp_seconds)}><span className={`frame frame-${index + 1}`}>{timecode(frame.timestamp_seconds)}</span></button>)}</div></aside><section className="graph-pane"><div className="panel-heading"><div><span className="section-label">SEMANTIC CONSTELLATION</span><h2>Evidence map</h2></div><span>{graph.nodes.length} nodes</span></div><div className="graph-canvas"><ReactFlow nodes={flowNodes} edges={flowEdges} fitView onNodeClick={(_, node) => { const value = graph.nodes.find((item) => item.id === node.id) ?? null; setSelected(value); if (value) jump(value.start_time); }}><Background gap={24} size={1} /><Controls showInteractive={false} /></ReactFlow></div>{selected && <div className="node-detail"><button aria-label="Close node detail" onClick={() => setSelected(null)}>x</button><small>{selected.type.replaceAll("_", " ")}</small><h3>{selected.label}</h3><p>{selected.summary}</p><div><time>{timecode(selected.start_time)}</time><button onClick={() => jump(selected.start_time)}>Jump to timestamp</button></div></div>}</section><aside className="analysis-pane"><div className="tabs"><button className="selected">Ask</button><button>Summary</button><button>Comments</button><button>Evidence</button></div><div className="ask"><label htmlFor="query">Ask this video</label><textarea id="query" value={query} onChange={(event) => setQuery(event.target.value)} /><button onClick={ask}>Analyze evidence</button></div>{answer ? <div className="answer"><h3>Analysis</h3><p>{answer.replace("## Evidence-backed answer\n\n", "")}</p><h3>Sources</h3>{evidence.map((item) => <button key={item.source_id} onClick={() => jump(item.start_time)} className="evidence"><time>{timecode(item.start_time)}</time><span>{item.text}</span></button>)}</div> : <div className="insight-placeholder"><strong>Start with an evidence question.</strong><p>Answers combine transcript, visual, and community signals with timestamp citations.</p></div>}<div className="comments"><div className="section-label">COMMUNITY SIGNALS</div>{comments.slice(0, 2).map((comment) => <button key={comment.id} onClick={() => jump(comment.assigned_timestamp_seconds)}><span>{comment.intent_label}</span><p>{comment.text}</p><small>{comment.like_count} likes / {timecode(comment.assigned_timestamp_seconds)}</small></button>)}</div></aside></section></main>;
}
