"use client";

import { useActionState, useState, useTransition } from "react";
import { searchResearchRecords, startResearch } from "./research-actions";

import { ResearchAssessment } from "./citation-evidence";

export default function ResearchForm({ initialPage }) {
  const [page, setPage] = useState(initialPage);
  const [selected, setSelected] = useState(initialPage.selected);
  const [topic, setTopic] = useState("");
  const [cves, setCves] = useState("");
  const [searching, searchTransition] = useTransition();
  const [state, action, pending] = useActionState(startResearch, {});

  function find(event) {
    event.preventDefault();
    const query = new FormData(event.currentTarget).get("query");
    searchTransition(async () => {
      const updated = await searchResearchRecords(query);
      if (updated.snapshot && updated.snapshot !== page.snapshot) setSelected([]);
      setPage(updated.error ? { ...page, error: updated.error } : updated);
    });
  }

  function toggle(record) {
    setSelected(items => items.some(item => item.record_id === record.record_id)
      ? items.filter(item => item.record_id !== record.record_id)
      : [...items, record].slice(0, 8));
  }

  return (
    <>
      <header className="section-header">
        <h1>Research</h1>
        <p>Assess a topic, CVEs, or selected intelligence records and save the findings locally.</p>
        <a href="/reports">Open writing workspace</a>
      </header>
      <section className="panel research-panel">
        <form className="search research-search" onSubmit={find}>
          <div>
            <label>Find records
              <input name="query" maxLength={100} placeholder="CVE, product, or keyword" />
            </label>
            <button className="button" disabled={searching || pending}>{searching ? "Searching…" : "Search records"}</button>
          </div>
        </form>
        {initialPage.transferError && <p className="notice" role="alert">{initialPage.transferError} <a href="/intelligence">Open Intelligence</a></p>}
        {page.error && <p role="alert" className="research-meta">{page.error}</p>}
        {!page.error && !page.records.length && <p className="research-meta">No matching local records.</p>}
        {!!page.records.length && (
          <fieldset className="research-picker" disabled={pending || searching}>
            <legend>Intelligence records <span className="research-meta">({selected.length}/8 selected)</span></legend>
            {page.records.map(record => {
              const checked = selected.some(item => item.record_id === record.record_id);
              return (
                <label key={record.record_id}>
                  <input type="checkbox" checked={checked} disabled={!checked && selected.length >= 8} onChange={() => toggle(record)} />
                  <span>{record.title} <small>{record.cve_id} {record.source_name}</small></span>
                </label>
              );
            })}
            {page.matched > page.records.length && <p className="research-meta">Showing {page.records.length} results. Refine the search to find other records.</p>}
          </fieldset>
        )}
        {selected.length > 0 && (
          <div className="research-selected">
            <strong>Selected</strong>
            {selected.map(item => <button className="button" key={item.record_id} type="button" disabled={pending || searching}
              onClick={() => toggle(item)} aria-label={`Remove ${item.title}`}>{item.cve_id || item.title} ×</button>)}
          </div>
        )}
        <form action={action} className="research-submit">
          <label>CVE identifiers
            <input name="cves" maxLength={400} value={cves}
              onChange={event => setCves(event.target.value)} placeholder="Separate multiple CVEs with spaces or commas" />
          </label>
          <label>Research topic
            <textarea name="topic" maxLength={500} rows={3} value={topic}
              onChange={event => setTopic(event.target.value)} placeholder="What would you like to assess?" />
          </label>
          <input type="hidden" name="snapshot" value={page.snapshot || ""} />
          {selected.map(item => <input key={item.record_id} type="hidden" name="record_id" value={item.record_id} />)}
          <p className="research-meta">Starting research sends the topic and matched public-source excerpts to OpenAI. Findings are saved locally.</p>
          <button className="button" disabled={pending || searching || (!topic.trim() && !cves.trim() && !selected.length)}>
            {pending ? "Researching…" : "New Research"}
          </button>
          {state.error && <p role="alert">{state.error}</p>}
        </form>
      </section>
      {!pending && state.result && <ResearchAssessment result={state.result} />}
    </>
  );
}
