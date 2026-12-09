"use client";

import { useState, useTransition } from "react";
import { sourceHref } from "./citation-evidence";
import {
  editorialStatus, generateArticle, openReview, readDraft, reviseArticle, saveManualDraft,
} from "./editorial-actions";

const formats = {
  technical_brief: "Technical brief",
  executive_summary: "Executive summary",
  public_article: "Public article",
};

export function Preview({ markdown, evidence }) {
  const verified = new Map(evidence.map(item => [item.citation, item.url]));
  const references = new Map();
  const lines = markdown.split(/\r?\n/).filter(line => {
    const match = line.match(/^\[(S\d+)\]: <(https:\/\/[^<>\s]+)>$/);
    if (!match) return true;
    if (verified.get(match[1]) === match[2]) references.set(match[1], sourceHref(match[2]));
    return false;
  });
  function content(line) {
    return line.split(/(\[S\d+\])/g).map((part, index) => {
      const destination = references.get(part.slice(1, -1));
      return destination && /^\[S\d+\]$/.test(part)
        ? <a key={index} href={destination} target="_blank" rel="noopener noreferrer">{part}</a>
        : part;
    });
  }
  return <div className="article-preview">{lines.map((line, index) => {
    if (/^#\s/.test(line)) return <h2 key={index}>{content(line.replace(/^#\s+/, ""))}</h2>;
    if (/^#{2,6}\s/.test(line)) return <h3 key={index}>{content(line.replace(/^#+\s+/, ""))}</h3>;
    if (/^[-*]\s/.test(line)) return <p className="preview-bullet" key={index}>• {content(line.slice(2))}</p>;
    return line.trim() ? <p key={index}>{content(line)}</p> : null;
  })}</div>;
}

export default function EditorialWorkspace({ initial, selection }) {
  const [workspace, setWorkspace] = useState(initial);
  const [pending, start] = useTransition();
  const [message, setMessage] = useState(initial.error || "");
  const [research, setResearch] = useState("");
  const [topic, setTopic] = useState("");
  const [cves, setCves] = useState("");
  const [format, setFormat] = useState("technical_brief");
  const [instructions, setInstructions] = useState("");
  const [feedback, setFeedback] = useState("");
  const [article, setArticle] = useState(null);
  const [markdown, setMarkdown] = useState("");
  const [editing, setEditing] = useState(false);
  const [evidence, setEvidence] = useState([]);
  const [selected, setSelected] = useState(selection?.selected || []);
  const usage = workspace.usage;

  async function setDraft(draft) {
    setArticle(draft);
    setMarkdown(draft.markdown);
    setEditing(false);
    setFeedback("");
    setEvidence([]);
    const detail = await openReview(draft.draft_id);
    setEvidence(detail.evidence || []);
  }

  function perform(handler, accepted, refresh = false) {
    setMessage("");
    start(async () => {
      const result = await handler();
      if (result.error) setMessage(result.error);
      else await accepted(result);
      if (refresh) {
        const updated = await editorialStatus();
        if (!updated.error) setWorkspace(updated);
      }
    });
  }

  function write(combined) {
    const parameters = {
      request_id: crypto.randomUUID(), format, instructions,
      ...(combined ? { research: { topic, cves: cves.split(/[\s,]+/).filter(Boolean),
        ...(selected.length ? { snapshot: selection.snapshot, record_ids: selected.map(item => item.record_id) } : {}),
      } }
        : { research_id: research }),
    };
    perform(() => generateArticle(parameters), setDraft, true);
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(markdown);
      setMessage("Markdown copied.");
    } catch {
      setMessage("Clipboard access is unavailable.");
    }
  }

  function download() {
    const url = URL.createObjectURL(new Blob([markdown], {type: "text/markdown;charset=utf-8"}));
    const link = document.createElement("a");
    link.href = url;
    link.download = `threatlens-${article.draft_id}.md`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return <>
    <header className="section-header">
      <h1>Reports</h1>
      <p>Draft and revise reports from saved research or selected intelligence.</p>
      <a href="/research">New Research</a>
      {" · "}<a href="/human-review">Human Review</a>
    </header>
    {selection?.transferError && <p className="notice" role="alert">{selection.transferError} <a href="/intelligence">Open Intelligence</a></p>}
    <section className="panel research-panel editorial-fields">
      <h2>Generate a draft</h2>
      {usage && !usage.enabled && <p className="research-meta">AI is disabled. <a href="/settings">Open Settings</a></p>}
      <label>Article format
        <select value={format} onChange={event => setFormat(event.target.value)}>
          {Object.entries(formats).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
      </label>
      <label>Writing instructions (optional)
        <textarea rows={2} maxLength={1000} value={instructions} onChange={event => setInstructions(event.target.value)} />
      </label>
      <label>Existing research
        <select value={research} onChange={event => setResearch(event.target.value)}>
          <option value="">Select saved research</option>
          {(workspace.research || []).map(item => (
            <option key={item.research_id} value={item.research_id}>
              {item.topic || item.cves.join(", ") || item.research_id} · {item.created_at.slice(0, 10)}
            </option>
          ))}
        </select>
      </label>
      <button className="button" disabled={!usage?.enabled || !research || pending} onClick={() => write(false)}>
        Generate Article from Existing Research
      </button>
      {!!selected.length && <div className="research-selected">
        <strong>Selected intelligence</strong>
        {selected.map(item => <button className="button" key={item.record_id} type="button" disabled={pending}
          onClick={() => setSelected(items => items.filter(record => record.record_id !== item.record_id))}
          aria-label={`Remove ${item.title}`}>{item.cve_id || item.title} ×</button>)}
      </div>}
      <label>CVE identifiers
        <input maxLength={400} placeholder="Separate CVEs with spaces or commas" value={cves} onChange={event => setCves(event.target.value)} />
      </label>
      <label>Research topic
        <input maxLength={500} value={topic} onChange={event => setTopic(event.target.value)} />
      </label>
      <button className="button" disabled={!usage?.enabled || pending || (!topic.trim() && !cves.trim() && !selected.length)} onClick={() => write(true)}>
        Research &amp; Write
      </button>
    </section>
    <section className="panel research-panel editorial-fields">
      <h2>Drafts</h2>
      <p className="research-meta">Drafts are unapproved. Finished and published articles require an approval workflow.</p>
      <label>Open draft
        <select disabled={pending} value={article?.draft_id || ""} onChange={event => {
          if (event.target.value) perform(() => readDraft(event.target.value), setDraft);
        }}>
          <option value="">Select a draft revision</option>
          {(workspace.drafts || []).map(item => (
            <option key={item.draft_id} value={item.draft_id}>
              {item.title} · {item.origin.replaceAll("_", " ")} · {item.created_at.slice(0, 19).replace("T", " ")}
            </option>
          ))}
        </select>
      </label>
      {article && <>
        <p className="research-meta">Draft · {formats[article.format]}</p>
        {article.feedback && <p>Previous revision feedback: {article.feedback}</p>}
        <div className="editorial-buttons">
          <button className="button" disabled={pending} onClick={() => setEditing(!editing)}>{editing ? "Hide editor" : "Manual Editing"}</button>
          <button className="button" disabled={pending} onClick={copy}>Copy Markdown</button>
          <button className="button" disabled={pending} onClick={download}>Download Markdown</button>
        </div>
        {editing && <label>Markdown editor
          <textarea rows={14} maxLength={14000} value={markdown} onChange={event => setMarkdown(event.target.value)} />
        </label>}
        {editing && <button className="button" disabled={pending || !markdown.trim() || markdown === article.markdown}
          onClick={() => perform(() => saveManualDraft({ draft_id: article.draft_id, markdown }), setDraft, true)}>Save Manual Revision</button>}
        <h3>Preview</h3>
        <Preview markdown={markdown} evidence={evidence} />
        <label>Revision feedback
          <textarea rows={2} maxLength={1000} value={feedback} onChange={event => setFeedback(event.target.value)} />
        </label>
        <button className="button" disabled={!usage?.enabled || pending || !feedback.trim() || !markdown.trim()}
          onClick={() => perform(() => reviseArticle({
            request_id: crypto.randomUUID(), draft_id: article.draft_id, markdown, feedback,
          }), setDraft, true)}>Request AI Edits</button>
      </>}
    </section>
    <p className="editorial-notice" role="status" aria-live="polite">{pending ? "Working…" : message}</p>
  </>;
}
