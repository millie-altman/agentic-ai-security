import { NextResponse } from "next/server";

export function proxy(request) {
  const host = request.headers.get("host") || "";
  if (!/^(localhost|127\.0\.0\.1)(:[0-9]+)?$/i.test(host)) {
    return new Response("Invalid host", { status: 400 });
  }
  return NextResponse.next();
}
