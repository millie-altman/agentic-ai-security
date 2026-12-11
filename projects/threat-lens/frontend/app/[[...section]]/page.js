import Link from "next/link";
import { notFound } from "next/navigation";
import { loadIntelligence } from "../intelligence-api";
import { searchResearchRecords } from "../research-actions";
import CatalogSelection from "../catalog-selection";
import Settings from "../settings";
import ResearchForm from "../research-form";
import EditorialWorkspace from "../editorial-workspace";
import { editorialStatus } from "../editorial-actions";
import { openReview, reviewArticles } from "../editorial-actions";
import ReviewWorkspace from "../review-workspace";
import LibraryPage from "../library-page";
import { RefreshIntelligence } from "../library-actions";

export const dynamic = "force-dynamic";

const sections = [
  ["intelligence", "Intelligence", "◎"],
  ["library", "Snapshots & Research Library", "▧"],
  ["research", "Research", "⌕"],
  ["reports", "Reports", "▤"],
  ["human-review", "Human Review", "◇"],
  ["publishing", "Publishing", "↗"],
  ["settings", "Settings", "⚙"],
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
          <Link href={"/" + slug} key={label} aria-current={slug === active ? "page" : undefined}>
            <span aria-hidden="true">{icon}</span>{label}
          </Link>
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

function Records({ records, selectable = false }) {
  return (
    <div className="table-scroll">
      <table aria-label="Intelligence records">
        <thead><tr>
          {selectable && <th scope="col">Select</th>}<th scope="col">Record</th><th scope="col">Published (UTC)</th><th scope="col">Source</th><th scope="col">CVSS</th>
          <th scope="col">EPSS probability</th><th scope="col">EPSS percentile</th>
          <th scope="col">Scoring date</th><th scope="col">CISA KEV</th>
        </tr></thead>
        <tbody>
          {records.map((record) => (
            <tr key={record.record_id}>
              {selectable && <td><input type="checkbox" name="record_id" value={record.record_id}
                aria-label={`Select ${record.title}`} /></td>}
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
              <td className="date">{record.source.source_published_at ? new Date(record.source.source_published_at).toISOString().slice(0, 10) : "Unavailable"}</td>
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
              <td><span className="catalog-status" data-status={kevStatus(record)}>{kevStatus(record)}</span></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function kevStatus(record) {
  if (record.kev_listed === false) return "Unlisted";
  if (record.kev_listed === true || (record.source.source_id === "cisa_kev" && record.known_exploited)) return "Listed";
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
          <RefreshIntelligence label="Update Intelligence" />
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

const catalogFields = {
  topic: ["Topic", { vulnerability: "Vulnerabilities", security_advisory: "Security advisories",
    threat_actor: "Threat actors", incident: "Incidents", indicator: "Indicators", news: "News", research: "Research" }],
  severity: ["CVSS severity", { critical: "Critical", high: "High", medium: "Medium", low: "Low", none: "None", unknown: "Unknown" }],
  kev: ["CISA KEV", { listed: "Listed", unlisted: "Unlisted", unknown: "Unavailable" }],
  sort: ["Sort by", { recent: "Newest first", oldest: "Oldest first", title: "Title A–Z", cvss: "Highest CVSS", epss: "Highest EPSS" }],
};
const rangeFields = {
  published_from: ["Published from (UTC)", "date"],
  published_to: ["Published through (UTC)", "date"],
  epss_min: ["Minimum EPSS (%)", "number"],
  epss_max: ["Maximum EPSS (%)", "number"],
};

function catalogFilters(params) {
  const result = {};
  for (const [name, value] of Object.entries(params)) {
    if (typeof value !== "string" || !value) continue;
    if (name === "q") result.q = Array.from(value).slice(0, 100).join("");
    if (name === "source" && /^[a-z0-9_-]{1,60}$/.test(value)) result.source = value;
    if (Object.hasOwn(catalogFields, name) && Object.hasOwn(catalogFields[name][1], value)) result[name] = value;
    if (Object.hasOwn(rangeFields, name)) {
      const type = rangeFields[name][1];
      if (type === "date" && /^\d{4}-\d{2}-\d{2}$/.test(value) &&
          !value.startsWith("0000") && !Number.isNaN(Date.parse(value)) &&
          new Date(value).toISOString().slice(0, 10) === value) result[name] = value;
      if (type === "number" && /^\d{1,3}(\.\d{1,6})?$/.test(value) && Number(value) <= 100) result[name] = value;
    }
  }
  return result;
}

function Intelligence({ data, filters, offset }) {
  function pageLink(nextOffset) {
    return "/intelligence?" + new URLSearchParams({ ...filters, offset: nextOffset });
  }

  return (
    <>
      <header className="section-header">
        <h1>Intelligence</h1>
        <p>Explore the latest verified snapshot and select records for research or reporting.</p>
        <RefreshIntelligence label="Update Intelligence" />
      </header>
      <section className="panel">
        <form className="search" method="get" action="/intelligence">
          <div className="catalog-fields">
            <label>Keyword
              <input name="q" maxLength={100} defaultValue={filters.q} placeholder="CVE, title, vendor or product" />
            </label>
            <label>Source
              <select name="source" defaultValue={filters.source || ""}>
                <option value="">All sources</option>
                {Object.entries(data.sources || {}).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
              </select>
            </label>
            {Object.entries(catalogFields).map(([name, [label, values]]) => (
              <label key={name}>{label}
                <select name={name} defaultValue={filters[name] || (name === "sort" ? "recent" : "")}>
                  {name !== "sort" && <option value="">Any</option>}
                  {Object.entries(values).map(([value, text]) => <option key={value} value={value}>{text}</option>)}
                </select>
              </label>
            ))}
            {Object.entries(rangeFields).map(([name, [label, type]]) => (
              <label key={name}>{label}
                <input name={name} type={type} defaultValue={filters[name]} {...(type === "number" ? { min: 0, max: 100, step: 0.000001 } : {})} />
              </label>
            ))}
          </div>
          <div><button className="button" type="submit">Apply filters</button>
            <a href="/intelligence">Reset filters</a></div>
        </form>
        <Status data={data} />
        {data.records?.length > 0 && <CatalogSelection key={pageLink(offset) + data.snapshot} snapshot={data.snapshot}>
          <Records records={data.records} selectable />
        </CatalogSelection>}
        {data.snapshot && !data.records.length && <p className="notice">
          {data.matched ? "This results page is empty. Return to the first page."
            : data.total ? "No records match these filters." : "This snapshot contains no records."}
        </p>}
        {data.snapshot && (
          <nav className="pager" aria-label="Results pages">
            <span>{data.records.length ? `${offset + 1}–${offset + data.records.length} of ` : ""}{formatCount.format(data.matched)} matches</span>
            <div>
              {offset > 0 && <Link className="button" href={pageLink(data.records.length ? Math.max(0, offset - pageSize) : 0)}>{data.records.length ? "Previous" : "First page"}</Link>}
              {offset + pageSize < data.matched && <Link className="button" href={pageLink(offset + pageSize)}>Next</Link>}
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
  if (section.length > 1 || (active && !sections.some(([slug]) => slug === active))) notFound();
  const filters = await searchParams;
  const catalog = catalogFilters(filters);
  const offset = typeof filters.offset === "string" && /^\d{1,7}$/.test(filters.offset)
    ? Math.min(Number(filters.offset), 1_000_000) : 0;
  const data = active === "" || active === "intelligence" ? await loadIntelligence(
    active ? { ...catalog, offset, limit: pageSize } : { limit: 6 },
  ) : null;
  const destination = active === "research" || (active === "reports" && filters.record_id !== undefined);
  const selected = destination ? await searchResearchRecords("", filters) : null;
  const editorial = ["reports", "settings"].includes(active) ? await editorialStatus() : null;
  const review = ["human-review", "publishing"].includes(active) ? await reviewArticles() : null;
  const linked = review?.articles?.find(item => item.draft_id === filters.draft);
  const initialDetail = linked ? await openReview(linked.draft_id) : null;

  return (
    <div className="shell">
      <Sidebar active={active} />
      <main>
        {active === "settings" ? (
          <Settings initial={editorial} />
        ) : active === "library" ? (
          <LibraryPage filters={filters} />
        ) : active === "research" ? (
          <ResearchForm initialPage={selected} />
        ) : active === "reports" ? (
          <EditorialWorkspace initial={editorial} selection={selected} />
        ) : review ? (
          <ReviewWorkspace initial={review} initialDetail={initialDetail} publishing={active === "publishing"} />
        ) : active ? (
          <Intelligence data={data} filters={catalog} offset={offset} />
        ) : <Overview data={data} />}
      </main>
    </div>
  );
}
