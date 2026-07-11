import Link from "next/link";

export default function SettingsPage() {
  return <main className="job-page"><header className="brand"><Link href="/" className="brand"><span className="mark">U</span><span>UnderCurrent <b>AI</b></span></Link></header><section className="job-card"><p className="eyebrow">PROVIDER SETTINGS</p><h1>Local configuration</h1><p>Providers are configured through the Compose environment so API keys never enter the browser.</p><ol><li>Mock mode<small>Keyless default for deterministic local development</small></li><li>OpenRouter free<small>Set LLM_PROVIDER=openrouter and LLM_API_KEY; LLM_MODEL defaults to openrouter/free</small></li><li>Official YouTube API<small>Set INGESTION_PROVIDER=auto and YOUTUBE_API_KEY, then select official_api_only</small></li><li>Local research<small>Set INGESTION_PROVIDER=auto; uses controlled yt-dlp, FFmpeg, and Tesseract tooling</small></li></ol></section></main>;
}
