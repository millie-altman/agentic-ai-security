import { apiUrl } from "../../intelligence-api";

export async function GET(request, { params }) {
  const { parts = [] } = await params;
  if (parts.length === 1 && parts[0] === "backup") return transfer("/library/backup");
  const [category, name, action] = parts;
  if (parts.length === 3 && ["processed", "research", "raw"].includes(category) &&
      /^[a-zA-Z0-9_.-]{1,100}\.json$/.test(name) && ["download", "backup"].includes(action)) {
    return transfer(`/library/${category}/${encodeURIComponent(name)}/${action}`);
  }
  return Response.json({ detail: "Unknown library download." }, { status: 404 });
}

export async function POST(request, { params }) {
  const { parts = [] } = await params;
  if (parts.length !== 1 || parts[0] !== "restore" || request.headers.get("x-threatlens-research") !== "1") {
    return Response.json({ detail: "An explicit restore request is required." }, { status: 403 });
  }
  return transfer("/library/restore", {
    method: "POST", body: request.body, duplex: "half",
    headers: {
      "Content-Type": request.headers.get("content-type") || "",
      "X-ThreatLens-Research": "1",
    },
  });
}

async function transfer(path, options) {
  try {
    const response = await fetch(apiUrl + path, {
      ...options, cache: "no-store", signal: AbortSignal.timeout(120000),
    });
    const headers = new Headers({ "Cache-Control": "no-store" });
    for (const field of ["content-type", "content-disposition"]) {
      if (response.headers.has(field)) headers.set(field, response.headers.get(field));
    }
    return new Response(response.body, { status: response.status, headers });
  } catch {
    return Response.json({ detail: "Local library storage is unavailable." }, { status: 503 });
  }
}
