"use client";

import { useActionState, useState, useTransition } from "react";
import { searchResearchRecords, startResearch } from "./research-actions";

const categories = {
  cve: "CVEs",
  affected_systems: "Affected systems",
  severity: "Severity",
  indicators: "Indicators",
  impact: "Impact",
  defensive_recommendations: "Defensive recommendations",
  uncertainties: "Uncertainties",
};
const percent = new Intl.NumberFormat("en-US", { style: "percent", maximumFractionDigits: 4 });

function Statement({ statement, researchId }) {
  return <p>{statement.text}{" "}
    {statement.citations.map(id => (
      <a className="citation" href={`#${researchId}-${id}`} key={id}>[{id}]</a>
    ))}
  </p>;
}

function ResearchResults({ result }) {
  const id = result.research_id;
  return (
    <section className="panel research-panel" aria-label="Research results">
      <h2>Research results</h2>
      <p className="research-meta">Saved locally · {id}</p>
      <h3>AI assessment</h3>
      <Statement statement={result.analysis.summary} researchId={id} />
      {Object.entries(categories).map(([category, label]) => {
        const findings = result.analysis.findings.filter(item => item.category === category);
        return (
          <div key={category}>
            <h4>{label}</h4>
            {findings.length ? findings.map((finding, index) => (
              <Statement key={index} statement={finding} researchId={id} />
            )) : <p className="research-meta">Unavailable in this assessment.</p>}
          </div>
        );
      })}
      <h3>Source-reported facts</h3>
      <p className="research-meta">These excerpts and fields come from the collected snapshot.</p>
      {!result.evidence.length && <p>No matching local evidence was available.</p>}
      <ul className="research-evidence">
        {result.evidence.map(item => (
          <li id={`${id}-${item.citation}`} key={item.citation}>
            <strong>[{item.citation}] {item.title}</strong>{" "}
            <a href={item.url} target="_blank" rel="noopener noreferrer">{item.source_name} ↗</a>
            {item.excerpt && <p>{item.excerpt}</p>}
            <p className="research-meta">
              {[item.cve, item.vendor, item.product, item.cvss_score == null ? null : `CVSS ${item.cvss_score}`,
                item.severity, item.kev_listed == null ? null : item.kev_listed ? "Listed in KEV" : "Unlisted in KEV"]
                .filter(Boolean).join(" · ")}
            </p>
            {item.epss && <p>EPSS {percent.format(item.epss.probability)} · Percentile{" "}
              {percent.format(item.epss.percentile)} · {item.epss.scoring_date}</p>}
            {!!item.indicators.length && <p>Source indicators {item.indicators.join(" · ")}</p>}
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function ResearchForm({ initialPage }) {
  const [page, setPage] = useState(initialPage);
  const [selected, setSelected] = useState([]);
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
        <p>Enter a topic or CVEs, or select intelligence records.</p>
        <a href="/reports">Open writing workspace</a>
      </header>
      <section className="panel research-panel">
        <form className="search research-search" onSubmit={find}>
          <div>
            <label>Find records
              <input name="query" maxLength={100} placeholder="CVE, product, or keyword" />
            </label>
            <button className="button" disabled={searching || pending}>Search records</button>
          </div>
        </form>
        {page.error && <p role="status" className="research-meta">{page.error}</p>}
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
      {!pending && state.result && <ResearchResults result={state.result} />}
    </>
  );
}
