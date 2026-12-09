const apiPort = Number(process.env.UVICORN_PORT ?? "8000");
export const apiUrl = `http://127.0.0.1:${apiPort}`;

export async function loadIntelligence(options) {
  try {
    const response = await fetch(
      `${apiUrl}/intelligence?` + new URLSearchParams(options),
      { cache: "no-store", signal: AbortSignal.timeout(5000) },
    );
    if (response.status === 503) return { error: "No saved intelligence snapshot could be verified." };
    if (response.status === 422) return { error: "Check the filter ranges. The start must be at or below the end." };
    if (response.ok) return await response.json();
  } catch {
    // Network and response errors use the same status message.
  }
  return { error: "The local intelligence API is unavailable." };
}
