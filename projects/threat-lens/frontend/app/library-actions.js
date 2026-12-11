"use client";

import { useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { analyzeSnapshot, generateArticle, refreshIntelligence } from "./editorial-actions";

export function RefreshIntelligence({ label = "Refresh Intelligence" }) {
  const router = useRouter();
  const [result, setResult] = useState(null);
  const [pending, start] = useTransition();

  return <div>
    <button type="button" className="button" disabled={pending} onClick={() => start(async () => {
      const next = await refreshIntelligence();
      setResult(next);
      if (next.processed_snapshot) router.refresh();
    })}>{pending ? "Collecting intelligence…" : label}</button>
    {result?.error && <p role="alert">{result.error}</p>}
    {result?.processed_snapshot && <p role="status">
      {result.status === "PARTIAL" ? "Partial collection." : "Collection complete."}
      {" "}{result.changes.added} new, {result.changes.updated} updated.
      {" "}<a href={`/library?category=processed&id=${encodeURIComponent(result.processed_snapshot)}`}>View Snapshot</a>
    </p>}
  </div>;
}

export function AnalyzeSnapshot({ id }) {
  const [result, setResult] = useState(null);
  const [pending, start] = useTransition();

  function submit(event) {
    event.preventDefault();
    const topic = new FormData(event.currentTarget).get("topic");
    start(async () => setResult(await analyzeSnapshot(id, topic)));
  }

  return <form onSubmit={submit} className="research-form">
    <label>Optional analysis topic<input name="topic" maxLength={500} /></label>
    <button className="button" disabled={pending}>{pending ? "Analyzing…" : "AI Analyze Snapshot"}</button>
    <p>Uses a sample of verified records and may consume API credits.</p>
    {result?.error && <p role="alert">{result.error}</p>}
    {result?.research_id && <p role="status">
      <a href={`/library?category=research&id=${result.research_id}.json`}>View saved AI analysis</a>
    </p>}
  </form>;
}

export function LibraryRestore() {
  const [message, setMessage] = useState("");
  const [pending, start] = useTransition();

  function restore(event) {
    event.preventDefault();
    const backup = new FormData(event.currentTarget).get("backup");
    setMessage("");
    start(async () => {
      try {
        const response = await fetch("/library-transfer/restore", {
          method: "POST", body: backup,
          headers: { "Content-Type": "application/json", "X-ThreatLens-Research": "1" },
        });
        const result = await response.json();
        setMessage(response.ok
          ? `Restored ${result.restored}. Already present ${result.already_present}. Refresh to see the library.`
          : (typeof result.detail === "string" ? result.detail : "The backup format is invalid."));
      } catch {
        setMessage("Local backup restoration is unavailable.");
      }
    });
  }

  return <form onSubmit={restore} className="research-form">
    <label>Backup JSON<input name="backup" type="file" accept=".json,application/json" required /></label>
    <button className="button" disabled={pending}>Restore backup</button>
    {message && <p role="status">{message}</p>}
  </form>;
}

export function WriteFromResearch({ id }) {
  const [result, setResult] = useState(null);
  const [pending, start] = useTransition();

  function write(event) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    start(async () => {
      setResult(await generateArticle({
        request_id: crypto.randomUUID(), research_id: id,
        format: fields.get("format"), instructions: fields.get("instructions"),
      }));
    });
  }

  return <form onSubmit={write} className="research-form">
    <label>Article format
      <select name="format">
        <option value="technical_brief">Technical brief</option>
        <option value="executive_summary">Executive summary</option>
        <option value="public_article">Public article</option>
      </select>
    </label>
    <label>Optional writing instructions<textarea name="instructions" maxLength={1000} /></label>
    <button className="button" disabled={pending}>{pending ? "Writing…" : "Generate article with AI"}</button>
    {result?.error && <p role="alert">{result.error}</p>}
    {result?.draft_id && <a href={`/human-review?draft=${result.draft_id}`}>Open generated draft</a>}
  </form>;
}
