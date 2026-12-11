"use server";

import { apiUrl, loadIntelligence } from "./intelligence-api";

export async function searchResearchRecords(query, transfer = {}) {
  const q = typeof query === "string" ? Array.from(query).slice(0, 100).join("") : "";
  const ids = [transfer.record_id].flat().filter(id => id !== undefined);
  const valid = ids.length <= 8 && typeof transfer.snapshot === "string" &&
    transfer.snapshot.length <= 100 && ids.every(id => typeof id === "string" &&
      /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(id));
  const params = new URLSearchParams({ q, limit: 25 });
  if (ids.length && valid) ids.forEach(id => params.append("record_id", id));
  const page = await loadIntelligence(params);
  const records = (page.records || []).map(({ record_id, title, cve_id, source }) => ({
    record_id, title, cve_id, source_name: source.source_name,
  }));
  const selected = ids.length && valid && page.snapshot === transfer.snapshot &&
    records.length === new Set(ids).size ? records : [];
  const transferError = ids.length && !selected.length
    ? "The selection could not be verified. Return to Intelligence and select the records again." : "";
  return {
    snapshot: page.snapshot,
    error: page.error,
    transferError,
    selected,
    matched: page.matched,
    records: transferError && valid ? [] : records,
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
