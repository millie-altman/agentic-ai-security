"use client";

import { useState, useTransition } from "react";
import { generateArticle } from "./editorial-actions";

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
