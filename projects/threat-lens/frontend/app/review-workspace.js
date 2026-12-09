"use client";

import { useState, useTransition } from "react";
import { AssessmentStatement, CitationEvidence } from "./citation-evidence";
import { Preview } from "./editorial-workspace";
import {
  decideReview, markPublished, openReview, reviseArticle, reviewArticles, saveManualDraft,
} from "./editorial-actions";

export default function ReviewWorkspace({ initial, initialDetail, publishing }) {
  const [articles, setArticles] = useState(initial.articles || []);
  const [detail, setDetail] = useState(initialDetail?.draft ? initialDetail : null);
  const [markdown, setMarkdown] = useState(initialDetail?.draft?.markdown || "");
  const [feedback, setFeedback] = useState("");
  const [editing, setEditing] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const [url, setUrl] = useState("");
  const [date, setDate] = useState("");
  const [message, setMessage] = useState(initial.error || initialDetail?.error || "");
  const [pending, start] = useTransition();
  const status = detail?.review.status;
  const mutable = detail && !["published", "superseded"].includes(status);
  const changed = detail && markdown !== detail.draft.markdown;

  function show(result) {
    setDetail(result);
    setMarkdown(result.draft.markdown);
    setEditing(false);
    setFeedback("");
    setConfirm(false);
    setUrl("");
    setDate("");
  }

  function perform(action, updateList = false) {
    setMessage("");
    start(async () => {
      const result = await action();
      if (result.error) setMessage(result.error);
      else {
        show(result);
        if (updateList) {
          const updated = await reviewArticles();
          if (updated.articles) setArticles(updated.articles);
        }
      }
    });
  }

  function save(withAI) {
    const input = {draft_id: detail.draft.draft_id, markdown};
    perform(async () => {
      const result = withAI
        ? await reviseArticle({...input, request_id: crypto.randomUUID(), feedback})
        : await saveManualDraft(input);
      return result.error ? result : openReview(result.draft_id);
    }, true);
  }

  function decide(decision) {
    perform(() => decideReview({draft_id: detail.draft.draft_id, sha256: detail.sha256, decision, feedback}), true);
  }

  function publish() {
    perform(() => markPublished({
      draft_id: detail.draft.draft_id, sha256: detail.sha256, confirmed: confirm,
      published_url: url.trim() || null, published_date: date || null,
    }), true);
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
    const href = URL.createObjectURL(new Blob([markdown], {type: "text/markdown;charset=utf-8"}));
    const link = document.createElement("a");
    link.href = href;
    link.download = `threatlens-${detail.article_id}.md`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(href), 1000);
  }

  return <>
    <header className="section-header">
      <h1>{publishing ? "Publishing" : "Human Review"}</h1>
      <p>{publishing ? "Record an article you have already published externally." : "Review the exact Markdown before approving it."}</p>
      <a href={publishing ? "/human-review" : "/publishing"}>{publishing ? "Human Review" : "Publishing"}</a>
    </header>
    <div className="review-columns">
      {[["draft", "Drafts"], ["finished", "Finished articles"], ["published", "Published articles"]].map(([key, label]) => (
        <section className="panel research-panel" key={key}>
          <h2>{label}</h2>
          {articles.filter(item => key === "draft" ? ["draft", "rejected"].includes(item.status) : item.status === key)
            .map(item => <button key={item.draft_id} className="button review-entry" disabled={pending}
              onClick={() => perform(() => openReview(item.draft_id))}>
              {item.title} {item.status === "rejected" && "· Rejected"}
              {item.verified === false && "· Integrity check failed"}
            </button>)}
          {!articles.some(item => key === "draft" ? ["draft", "rejected"].includes(item.status) : item.status === key)
            && <p className="research-meta">No articles.</p>}
        </section>
      ))}
    </div>
    {detail && <section className="panel research-panel editorial-fields">
      <h2>{detail.draft.title}</h2>
      <p className="research-meta">{status} · SHA-256 {detail.sha256}</p>
      {detail.review.verified === false && <p role="alert">The approved file failed integrity verification. Publication and export are blocked.</p>}
      {detail.review.published_url && <a href={detail.review.published_url} target="_blank" rel="noopener noreferrer">External publication ↗</a>}
      {detail.review.published_date && <p>External publication date {detail.review.published_date}</p>}
      <div className="editorial-buttons">
        <button className="button" disabled={pending || changed || detail.review.verified === false} onClick={copy}>Copy Markdown</button>
        <button className="button" disabled={pending || changed || detail.review.verified === false} onClick={download}>Download Markdown</button>
        {!publishing && mutable && <button className="button" disabled={pending} onClick={() => setEditing(!editing)}>
          {editing ? "Hide editor" : "Manual Editing"}
        </button>}
      </div>
      {editing && <>
        <label>Markdown<textarea rows={10} maxLength={14000} value={markdown} onChange={e => setMarkdown(e.target.value)} /></label>
        <button className="button" disabled={pending || (!changed && !detail.citations.needs_references) || !markdown.trim()} onClick={() => save(false)}>Save Manual Revision</button>
      </>}
      <h3>Preview</h3>
      <Preview markdown={markdown} evidence={detail.evidence} />
      {detail.citations.issues.length > 0 && <div>
        <h3>Citation review</h3>
        <ul>{detail.citations.issues.map(issue => <li key={issue}>{issue}</li>)}</ul>
      </div>}
      <CitationEvidence evidence={detail.evidence} anchor={detail.draft.draft_id} used={detail.citations.used} />
      <h3>AI assessment uncertainties</h3>
      {detail.uncertainties.length ? detail.uncertainties.map((item, index) =>
        <AssessmentStatement key={index} statement={item} anchor={detail.draft.draft_id} />
      ) : <p>No uncertainties were recorded in the assessment.</p>}
      {!publishing && mutable && <>
        <label>Review feedback<textarea rows={3} maxLength={1000} value={feedback} onChange={e => setFeedback(e.target.value)} /></label>
        <div className="editorial-buttons">
          <button className="button" disabled={pending || changed || status !== "draft" || !detail.citations.valid} onClick={() => decide("approve")}>Approve</button>
          <button className="button" disabled={pending || changed || status === "rejected"} onClick={() => decide("reject")}>Reject</button>
          <button className="button" disabled={pending || !feedback.trim() || !markdown.trim()} onClick={() => save(true)}>Request AI Revision</button>
        </div>
      </>}
      {publishing && status === "finished" && detail.review.verified && <>
        <label>Published URL (optional)<input type="url" value={url} onChange={e => setUrl(e.target.value)} /></label>
        <label>Published date (optional)<input type="date" value={date} onChange={e => setDate(e.target.value)} /></label>
        <label className="publication-confirm"><input type="checkbox" checked={confirm} onChange={e => setConfirm(e.target.checked)} />
          I confirm this exact approved article has already been published externally.
        </label>
        <button className="button" disabled={!confirm || pending || !detail.citations.valid} onClick={publish}>Mark as Published</button>
      </>}
      <h3>Revision history</h3>
      <ol>{detail.revisions.map(item => <li key={item.draft_id}>
        <button className="button" disabled={pending || item.draft_id === detail.draft.draft_id}
          onClick={() => perform(() => openReview(item.draft_id))}>{item.origin.replaceAll("_", " ")} · {item.created_at.slice(0, 19).replace("T", " ")}</button>
        {item.feedback && <span> {item.feedback}</span>}
      </li>)}</ol>
      {!!detail.history.length && <ul>{detail.history.map((item, index) => <li key={index}>
        {item.event.replaceAll("_", " ")} · {item.occurred_at.slice(0, 19).replace("T", " ")} {item.feedback}
      </li>)}</ul>}
    </section>}
    <p className="editorial-notice" role="status" aria-live="polite">{pending ? "Working…" : message}</p>
  </>;
}
