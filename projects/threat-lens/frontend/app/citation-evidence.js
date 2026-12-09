const categories = {
  cve: "CVEs", affected_systems: "Affected systems", severity: "Severity",
  indicators: "Indicators", impact: "Impact",
  defensive_recommendations: "Defensive recommendations", uncertainties: "Uncertainties",
};
const percent = new Intl.NumberFormat("en-US", { style: "percent", maximumFractionDigits: 4 });

export function sourceHref(value) {
  try {
    const url = new URL(value);
    if (url.protocol === "https:" && !url.username && !url.password && !url.port && !url.hash) return url.href;
  } catch {
    // Unverified source locations are rendered without links.
  }
  return null;
}

export function AssessmentStatement({ statement, anchor, indicateMissing = false }) {
  return <p>{statement.text}{" "}
    {statement.citations.map(id => <a className="citation" href={`#${anchor}-${id}`} key={id}>[{id}]</a>)}
    {indicateMissing && statement.citations.length === 0 && <small className="research-meta">Citation missing. Verify this assessment.</small>}
  </p>;
}

export function CitationEvidence({ evidence, anchor, used }) {
  return <>
    <h3>Source-reported evidence</h3>
    {!evidence.length && <p>No verified source evidence is available.</p>}
    <ul className="research-evidence">
      {evidence.map(item => {
        const href = sourceHref(item.url);
        const origin = sourceHref(item.source_url);
        return <li id={`${anchor}-${item.citation}`} key={item.citation}>
          <strong>[{item.citation}] {item.title}</strong>
          {used && <small className="research-meta"> · {used.includes(item.citation) ? "Cited in article" : "Available evidence"}</small>}
          <p>{href ? <a href={href} target="_blank" rel="noopener noreferrer">{item.source_name} original source ↗</a> : item.source_name}
            {origin && origin !== href && <> · <a href={origin} target="_blank" rel="noopener noreferrer">Collection endpoint ↗</a></>}
          </p>
          <p className="research-meta">Source publication {item.published_at || "Unavailable"} · Retrieved {item.retrieved_at || "Unavailable"}</p>
          {item.excerpt && <p>{item.excerpt}</p>}
          <p className="research-meta">
            {[item.cve, item.vendor, item.product, item.cvss_score == null ? null : `CVSS ${item.cvss_score}`,
              item.severity, item.kev_listed == null ? null : item.kev_listed ? "Listed in KEV" : "Unlisted in KEV"]
              .filter(Boolean).join(" · ")}
          </p>
          {item.epss && <p>EPSS {percent.format(item.epss.probability)} · Percentile{" "}
            {percent.format(item.epss.percentile)} · Score date {item.epss.scoring_date}</p>}
          {!!item.indicators.length && <p>Source indicators {item.indicators.join(" · ")}</p>}
        </li>;
      })}
    </ul>
  </>;
}

export function ResearchAssessment({ result }) {
  const id = result.research_id;
  return <section className="panel research-panel" aria-label="Research results">
    <h2>Research results</h2>
    <h3>AI assessment</h3>
    <AssessmentStatement statement={result.analysis.summary} anchor={id} indicateMissing />
    {result.analysis.findings.map((finding, index) => <div key={index}>
      <h4>{categories[finding.category]}</h4>
      <AssessmentStatement statement={finding} anchor={id} indicateMissing={finding.category !== "uncertainties"} />
    </div>)}
    <CitationEvidence evidence={result.evidence} anchor={id} />
  </section>;
}
