import type { NextRequest } from "next/server";

export const runtime = "nodejs";

async function proxy(req: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  if (path.some((part) => part === "." || part === ".." || part.includes("/"))) {
    return Response.json({ error: { message: "Caminho inválido." } }, { status: 400 });
  }
  const backend = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";
  const url = new URL("/api/" + path.map(encodeURIComponent).join("/"), backend);
  url.search = req.nextUrl.search;
  const headers = new Headers();
  for (const name of ["authorization", "content-type", "range"]) {
    const value = req.headers.get(name);
    if (value) headers.set(name, value);
  }
  const config: RequestInit & { duplex?: "half" } = { method: req.method, headers, cache: "no-store",
    redirect: "manual", signal: req.signal };
  if (req.body) {
    config.body = req.body;
    config.duplex = "half";
  }
  try {
    const result = await fetch(url, config);
    const responseHeaders = new Headers({ "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" });
    for (const name of ["content-type", "content-disposition", "content-range", "www-authenticate", "x-medguard-media-type"]) {
      const value = result.headers.get(name);
      if (value) responseHeaders.set(name, value);
    }
    return new Response(result.body, { status: result.status, headers: responseHeaders });
  } catch {
    return Response.json({ error: { message: "A API está indisponível. Tente novamente." } }, { status: 503 });
  }
}

export { proxy as GET, proxy as POST, proxy as PATCH, proxy as PUT };
