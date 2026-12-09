import { apiUrl } from "./intelligence-api";
import { LibraryRestore, WriteFromResearch } from "./library-actions";

async function read(path) {
  try {
    const response = await fetch(apiUrl + path, { cache: "no-store", signal: AbortSignal.timeout(12000) });
    if (response.ok) return await response.json();
  } catch {
    // Display a uniform local storage error.
  }
  return null;
}

function entryUrl(category, id) {
  return "/library?" + new URLSearchParams({ category, id });
}

function Preview({ detail, category, id }) {
  if (!detail) return <p role="alert">A verified preview is unavailable.</p>;
  const { content, count, articles = [], research = [] } = detail;
  const raw = content.metadata?.raw_snapshot;
  const canLink = typeof content.snapshot === "string" && /^intelligence_[\w]+\.json$/.test(content.snapshot);
  return <section className="panel research-panel">
    <h2>Snapshot preview</h2>
    <p>{category === "research" ? "AI assessment" : "Collected intelligence"} · {count} {category === "research" ? "findings" : "records"}</p>
    <p><a download href={`/library-transfer/${category}/${encodeURIComponent(id)}/download`}>Download JSON</a></p>
    <p><a download href={`/library-transfer/${category}/${encodeURIComponent(id)}/backup`}>Export this snapshot for restore</a></p>
    {typeof raw === "string" && /^cisa_kev_[\w]+\.json$/.test(raw) &&
      <p><a download href={`/library-transfer/raw/${encodeURIComponent(raw)}/download`}>Download raw CISA catalog</a>{" · "}
        <a download href={`/library-transfer/raw/${encodeURIComponent(raw)}/backup`}>Export raw catalog for restore</a></p>}
    {canLink && <p><a href={entryUrl("processed", content.snapshot)}>Original collection snapshot</a></p>}
    {research.map(item => <p key={item.id}><a href={entryUrl("research", item.id)}>{item.topic || "Linked research"}</a></p>)}
    {articles.map(item => <p key={item.draft_id}>
      <a href={`/${item.status === "published" ? "publishing" : "human-review"}?draft=${item.draft_id}`}>{item.title}</a>
      {" · "}{item.status}{item.verified === false && " · Integrity check failed"}
    </p>)}
    {content.records && count > content.records.length && <p>Showing the first {content.records.length} records.</p>}
    <pre style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere", maxHeight: "28rem", overflow: "auto" }}>
      {JSON.stringify(content, null, 2)}
    </pre>
    {category === "research" && <WriteFromResearch key={id} id={content.research_id} />}
  </section>;
}

export default async function LibraryPage({ filters }) {
  const q = typeof filters.q === "string" ? filters.q.slice(0, 100) : "";
  const source = typeof filters.source === "string" ? filters.source.slice(0, 60) : "";
  const day = typeof filters.day === "string" && /^\d{4}-\d{2}-\d{2}$/.test(filters.day) ? filters.day : "";
  const offset = typeof filters.offset === "string" && /^\d{1,7}$/.test(filters.offset)
    ? Math.min(Number(filters.offset), 1_000_000) : 0;
  const { category, id } = filters;
  const kinds = { processed: "Collection", research: "Research assessment", raw: "Raw CISA catalog" };
  const selected = ["processed", "research", "raw"].includes(category) && typeof id === "string" &&
    /^[a-zA-Z0-9_-]{1,90}\.json$/.test(id);
  const params = new URLSearchParams({ q, source, offset });
  const kind = ["processed", "research", "raw"].includes(filters.kind) ? filters.kind : "";
  if (kind) params.set("category", kind);
  if (day) params.set("day", day);
  const [listing, detail] = await Promise.all([
    read("/library?" + params),
    selected ? read(`/library/${category}/${encodeURIComponent(id)}`) : null,
  ]);
  const page = next => "/library?" + new URLSearchParams({ q, source, day, kind, offset: next });

  return <>
    <header className="section-header"><h1>Snapshots and Research Library</h1>
      <p>Browse collected intelligence and saved AI assessments.</p>
    </header>
    <section className="panel research-panel">
      <form className="search" action="/library" method="get">
        <div>
          <label>CVE or topic<input name="q" defaultValue={q} maxLength={100} /></label>
          <label>Source ID<input name="source" defaultValue={source} maxLength={60} placeholder="cisa_kev" /></label>
          <label>Date (UTC)<input name="day" type="date" defaultValue={day} /></label>
          <label>Entry type<select name="kind" defaultValue={kind}>
            <option value="">Collections and research</option>
            <option value="processed">Collections</option>
            <option value="research">Research</option>
            <option value="raw">Raw CISA catalogs</option>
          </select></label>
          <button className="button">Search</button>
        </div>
      </form>
      {!listing ? <p role="alert">The local library is unavailable.</p> :
        <><p>{listing.total} matching snapshots</p>
          {listing.entries.map(row => <article className="research-panel" key={row.id}>
            <h3>{row.integrity === "verified"
              ? <a href={entryUrl(row.category, row.id)}>{row.topic || kinds[row.category]}</a>
              : "Unavailable snapshot"}</h3>
            <p>{row.created_at || "Timestamp unavailable"} · {row.integrity === "verified"
              ? `Verified · ${row.count} ${row.category === "research" ? "findings" : "records"}`
              : "Integrity check failed"}</p>
            {row.integrity === "failed" && <p style={{ overflowWrap: "anywhere" }}><code>{row.id}</code></p>}
            {row.collection_status && <p>{row.collection_status === "PARTIAL" ? "Partial collection" : "Successful collection"}</p>}
            {row.sources?.length > 0 && <p>{row.sources.join(", ")}</p>}
          </article>)}
          <nav className="pager" aria-label="Library pages">
            {offset > 0 && <a href={page(Math.max(0, offset - 20))}>Previous</a>}
            {offset + 20 < listing.total && <a href={page(offset + 20)}>Next</a>}
          </nav>
        </>}
    </section>
    {selected && <Preview detail={detail} id={id} category={category} />}
    <section className="panel research-panel">
      <h2>Local backup</h2>
      <p><a download href="/library-transfer/backup">Export snapshots and research</a></p>
      <LibraryRestore />
    </section>
  </>;
}
