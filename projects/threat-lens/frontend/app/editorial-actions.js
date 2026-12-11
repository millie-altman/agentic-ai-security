"use server";

import { apiUrl } from "./intelligence-api";

async function request(path, body) {
  try {
    const response = await fetch(`${apiUrl}${path}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(body === undefined ? 7000 : 240000),
      ...(body === undefined ? {} : {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-ThreatLens-Research": "1" },
        body: JSON.stringify(body),
      }),
    });
    const data = await response.json();
    if (response.ok) return data;
    if (typeof data.detail === "string") return { error: data.detail };
  } catch {
    // Keep network errors and internals out of the UI.
  }
  return { error: "The local editorial workflow is unavailable." };
}

export async function editorialStatus() { return request("/editorial"); }
export async function changeAI(enabled) { return request("/editorial/ai", { enabled }); }
export async function readDraft(id) { return request("/drafts/" + encodeURIComponent(id)); }
export async function generateArticle(parameters) { return request("/writing", parameters); }
export async function reviseArticle(parameters) { return request("/writing/edit", parameters); }
export async function saveManualDraft(parameters) { return request("/drafts/manual", parameters); }
export async function reviewArticles() { return request("/review"); }
export async function openReview(id) { return request("/review/" + encodeURIComponent(id)); }
export async function decideReview(parameters) { return request("/review/decision", parameters); }
export async function markPublished(parameters) { return request("/review/publish", parameters); }
export async function refreshIntelligence() { return request("/intelligence/refresh", {}); }
export async function analyzeSnapshot(id, topic) {
  return request(`/library/processed/${encodeURIComponent(id)}/analyze`, { topic });
}
