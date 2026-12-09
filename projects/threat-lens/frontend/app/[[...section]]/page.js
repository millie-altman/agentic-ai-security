import { notFound } from "next/navigation";
import { loadIntelligence } from "../intelligence-api";
import { searchResearchRecords } from "../research-actions";
import ResearchForm from "../research-form";
import EditorialWorkspace from "../editorial-workspace";
import { editorialStatus } from "../editorial-actions";
import { openReview, reviewArticles } from "../editorial-actions";
import ReviewWorkspace from "../review-workspace";
import LibraryPage from "../library-page";

export const dynamic = "force-dynamic";

const sections = [
  ["", "Overview", "◈"],
  ["intelligence", "Intelligence", "◎"],
  ["library", "Snapshots and Research Library", "▧"],
  ["research", "Research", "⌕"],
  ["reports", "Reports", "▤"],
  ["human-review", "Human Review", "◇"],
  ["publishing", "Publishing", "↗"],
];

const pageSize = 25;
const formatCount = new Intl.NumberFormat("en-US");
const formatPercent = new Intl.NumberFormat("en-US", {
  style: "percent", maximumFractionDigits: 4,
});
const formatDate = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium", timeStyle: "short", timeZone: "UTC",
});

function Sidebar({ active }) {
  return (
    <aside className="sidebar">
      <a className="brand" href="/"><span aria-hidden="true">◈</span>ThreatLens</a>
      <nav aria-label="Dashboard">
        {sections.map(([slug, label, icon]) => (
          <a href={"/" + slug} key={label} aria-current={slug === active ? "page" : undefined}>
            <span aria-hidden="true">{icon}</span>{label}
          </a>
        ))}
      </nav>
      <div className="local"><span aria-hidden="true" />Local workspace</div>
    </aside>
  );
}

function Status({ data }) {
  if (data.error) return <p className="notice" role="alert">{data.error}</p>;
  if (!data.snapshot) {
    return <p className="notice">Run <code>python main.py</code> from ThreatLens to collect the first snapshot, then refresh.</p>;
  }
  return null;
}

function Records({ records }) {
  return (
    <div className="table-scroll">
      <table aria-label="Intelligence records">
        <thead><tr>
          <th scope="col">Record</th><th scope="col">Source</th><th scope="col">CVSS</th>
          <th scope="col">EPSS probability</th><th scope="col">EPSS percentile</th>
          <th scope="col">Scoring date</th><th scope="col">CISA KEV</th>
        </tr></thead>
        <tbody>
          {records.map((record) => (
            <tr key={record.record_id}>
              <td>
                <details>
                  <summary>
                    {record.cve_id && record.cve_id !== record.title && <span className="cve">{record.cve_id}</span>}
                    <span>{record.title}</span>
                  </summary>
                  <p>{record.description}</p>
                  {(record.vendor || record.product) && <p><strong>Product</strong> {[record.vendor, record.product].filter(Boolean).join(" · ")}</p>}
                  {record.date_added && <p><strong>Added to KEV</strong> {record.date_added}</p>}
                  {record.source.source_id === "cisa_kev" && <p><strong>Ransomware use</strong> {record.ransomware_association === "Known" ? "Known" : "Unavailable"}</p>}
                  {record.remediation && <p><strong>Required action</strong> {record.remediation}</p>}
                  {record.remediation_due_date && <p><strong>Due date</strong> {record.remediation_due_date}</p>}
                </details>
              </td>
              <td><SourceLink source={record.source} /></td>
              <td>
                {record.cvss_score == null ? "Unavailable" : (
                  <>{record.cvss_score.toFixed(1)}{record.severity !== "unknown" && <span className="severity"> {record.severity}</span>}
                  <small>v{record.cvss_version}</small></>
                )}
              </td>
              <td>{record.epss ? formatPercent.format(record.epss.probability) : "Unavailable"}</td>
              <td>{record.epss ? formatPercent.format(record.epss.percentile) : "Unavailable"}</td>
              <td className="date">{record.epss?.scoring_date || "Unavailable"}</td>
              <td>{kevStatus(record)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function kevStatus(record) {
  if (record.kev_listed === true || (record.source.source_id === "cisa_kev" && record.known_exploited)) return "Listed";
  if (record.kev_listed === false) return "Unlisted";
  return "Unavailable";
}

function SourceLink({ source }) {
  try {
    const url = new URL(source.article_url || source.source_url);
    if (url.protocol === "https:" && !url.username && !url.password && !url.port) {
      return <a href={url.href} target="_blank" rel="noopener noreferrer">{source.source_name} <span aria-hidden="true">↗</span></a>;
    }
  } catch {
    // Source metadata remains readable with a malformed link.
  }
  return source.source_name;
}

function Overview({ data }) {
  return (
    <>
      <header className="hero">
        <div className="lens" aria-hidden="true"><span /></div>
        <div className="hero-copy">
          <p className="eyebrow">Threat intelligence workbench</p>
          <h1>Overview</h1>
          <p>Track vulnerabilities, advisories, and security news from authorized sources.</p>
          <a className="button" href="/intelligence">Browse intelligence <span aria-hidden="true">↗</span></a>
        </div>
      </header>
      <div className="metrics">
        <article><h2>Intelligence records</h2><p>{data.snapshot ? formatCount.format(data.total) : "—"}</p></article>
        <article><h2>Known ransomware use</h2><p>{data.snapshot ? formatCount.format(data.known_ransomware) : "—"}</p></article>
        <article><h2>Latest snapshot</h2><p className="timestamp">{data.collected_at ? formatDate.format(new Date(data.collected_at)) + " UTC" : data.snapshot ? "Empty catalog" : "—"}</p></article>
      </div>
      <section className="panel">
        <div className="panel-heading"><h2>Recent intelligence</h2></div>
        <Status data={data} />
        {data.records?.length > 0 && <Records records={data.records} />}
        {data.snapshot && !data.total && <p className="notice">This snapshot contains no records.</p>}
      </section>
    </>
  );
}

function Intelligence({ data, query, source, offset }) {
  function pageLink(nextOffset) {
    return "/intelligence?" + new URLSearchParams({ q: query, source, offset: nextOffset });
  }

  return (
    <>
      <header className="section-header">
        <p className="eyebrow">Source catalog</p>
        <h1>Intelligence</h1>
        <p>Browse the latest local snapshot and inspect source details.</p>
      </header>
      <section className="panel">
        <form className="search" method="get" action="/intelligence">
          <div>
            <label>Search the catalog
              <input name="q" maxLength={100} defaultValue={query} placeholder="CVE, title, vendor or product" />
            </label>
            <label>Source
              <select name="source" defaultValue={source}>
                <option value="">All sources</option>
                {Object.entries(data.sources || {}).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
              </select>
            </label>
            <button className="button" type="submit">Search</button>
            {(query || source) && <a href="/intelligence">Clear</a>}
          </div>
        </form>
        <Status data={data} />
        {data.records?.length > 0 && <Records records={data.records} />}
        {data.snapshot && !data.records.length && <p className="notice">No records on this page.</p>}
        {data.snapshot && (
          <nav className="pager" aria-label="Results pages">
            <span>{data.records.length ? `${offset + 1}–${offset + data.records.length} of ` : ""}{formatCount.format(data.matched)} matches</span>
            <div>
              {offset > 0 && <a className="button" href={pageLink(Math.max(0, offset - pageSize))}>Previous</a>}
              {offset + pageSize < data.matched && <a className="button" href={pageLink(offset + pageSize)}>Next</a>}
            </div>
          </nav>
        )}
      </section>
    </>
  );
}

export default async function Dashboard({ params, searchParams }) {
  const { section = [] } = await params;
  const active = section[0] || "";
  const current = sections.find(([slug]) => slug === active);
  if (!current || section.length > 1) notFound();
  const [, label, , planned] = current;
  const filters = await searchParams;
  const query = typeof filters.q === "string" ? Array.from(filters.q).slice(0, 100).join("") : "";
  const source = typeof filters.source === "string" && /^[a-z0-9_-]{1,60}$/.test(filters.source) ? filters.source : "";
  const offset = typeof filters.offset === "string" && /^\d{1,7}$/.test(filters.offset)
    ? Math.min(Number(filters.offset), 1_000_000)
    : 0;
  const data = active === "" || active === "intelligence" ? await loadIntelligence(
    active ? { q: query, source, offset, limit: pageSize } : { limit: 6 },
  ) : null;
  const researchRecords = active === "research" ? await searchResearchRecords("") : null;
  const editorial = active === "reports" ? await editorialStatus() : null;
  const review = ["human-review", "publishing"].includes(active) ? await reviewArticles() : null;
  const linked = review?.articles?.find(item => item.draft_id === filters.draft);
  const initialDetail = linked ? await openReview(linked.draft_id) : null;

  return (
    <div className="shell">
      <Sidebar active={active} />
      <main>
        {planned ? (
          <section className="section-header">
            <span className="planned">Not implemented</span>
            <h1>{label}</h1>
            <p>{planned}</p>
          </section>
        ) : active === "library" ? (
          <LibraryPage filters={filters} />
        ) : active === "research" ? (
          <ResearchForm initialPage={researchRecords} />
        ) : active === "reports" ? (
          <EditorialWorkspace initial={editorial} />
        ) : review ? (
          <ReviewWorkspace initial={review} initialDetail={initialDetail} publishing={active === "publishing"} />
        ) : active ? (
          <Intelligence data={data} query={query} source={source} offset={offset} />
        ) : <Overview data={data} />}
      </main>
    </div>
  );
}
