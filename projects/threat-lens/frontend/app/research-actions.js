"use server";

import { apiUrl, loadIntelligence } from "./intelligence-api";

export async function searchResearchRecords(query) {
  const q = typeof query === "string" ? Array.from(query).slice(0, 100).join("") : "";
  const page = await loadIntelligence({ q, limit: 25 });
  return {
    snapshot: page.snapshot,
    error: page.error,
    matched: page.matched,
    records: (page.records || []).map(({ record_id, title, cve_id, source }) => ({
      record_id, title, cve_id, source_name: source.source_name,
    })),
  };
}

export async function startResearch(previous, form) {
  const topic = form.get("topic");
  const recordIds = form.getAll("record_id");
  const snapshot = form.get("snapshot");
  const cves = String(form.get("cves") || "").split(/[\s,]+/).filter(Boolean);
  if (typeof topic !== "string" || topic.length > 500 || recordIds.length > 8) {
    return { error: "Enter a topic of up to 500 characters or select up to eight records." };
  }
  try {
    const response = await fetch(`${apiUrl}/research`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json", "X-ThreatLens-Research": "1",
        "X-ThreatLens-Request-Id": crypto.randomUUID(),
      },
      body: JSON.stringify({ topic, cves, record_ids: recordIds, snapshot: snapshot || null }),
      cache: "no-store",
      signal: AbortSignal.timeout(120_000),
    });
    const data = await response.json();
    if (response.ok) return { result: data };
    if (typeof data.detail === "string") return { error: data.detail };
  } catch {
    // Browser-visible failures never contain request or provider details.
  }
  return { error: "Research is unavailable. Try again or check the local API." };
}
