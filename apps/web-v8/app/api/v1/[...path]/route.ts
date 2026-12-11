import { NextRequest } from "next/server";
import { readFile } from "node:fs/promises";

export const runtime = "nodejs";
type Context = RouteContext<"/api/v1/[...path]">;

async function forward(request: NextRequest, { params }: Context) {
  const { path } = await params;
  const target = new URL(
    "/api/v1/" + path.map(encodeURIComponent).join("/"),
    process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000",
  );
  if (!target.pathname.startsWith("/api/v1/")) {
    return Response.json({ detail: "无效的 API 路径" }, { status: 404 });
  }
  target.search = request.nextUrl.search;
  const headers = new Headers();
  for (const name of ["cookie", "content-type", "x-globallead-request"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  const modelRequest = request.method === "POST" && (
    path.join("/") === "catalog/analyze-list" ||
    path.join("/") === "outreach-drafts/generate" ||
    path.join("/") === "extraction-templates/propose" ||
    (path[0] === "search-jobs" && path.at(-1) === "deepseek-preview")
  );
  try {
    // Optional server-side QA gateway authentication. Keep credentials in the
    // existing secret file and send them only to the explicitly pinned HTTPS origin.
    const gatewaySecret = process.env.API_GATEWAY_PASSWORD_FILE;
    if (gatewaySecret) {
      if (target.protocol !== "https:" || target.origin !== process.env.API_GATEWAY_ORIGIN) {
        throw new Error("QA gateway origin mismatch");
      }
      const username = process.env.API_GATEWAY_USERNAME;
      if (!username || username.includes(":")) throw new Error("Invalid QA gateway username");
      const password = (await readFile(gatewaySecret, "utf8")).trim();
      if (!password) throw new Error("Empty QA gateway secret");
      headers.set("Authorization", "Basic " + Buffer.from(`${username}:${password}`).toString("base64"));
    }
    const upstream = await fetch(target, {
      method: request.method,
      headers,
      body: request.method === "GET" ? undefined : await request.arrayBuffer(),
      cache: "no-store",
      redirect: "manual",
      signal: AbortSignal.timeout(
        modelRequest ? 100_000
          : path.join("/").startsWith("deepseek/search") || (path[0] === "catalog" && path[1] === "local") ? 60_000
          : path[0] === "open-reference" || path.at(-1) === "gleif" ? 28_000 : 10_000,
      ),
    });
    const outputHeaders = new Headers({ "Cache-Control": "no-store" });
    const type = upstream.headers.get("content-type");
    if (type) outputHeaders.set("Content-Type", type);
    for (const cookie of upstream.headers.getSetCookie()) outputHeaders.append("Set-Cookie", cookie);
    return new Response(upstream.body, { status: upstream.status, headers: outputHeaders });
  } catch {
    return Response.json({ detail: "API 暂时不可用，请重试" }, { status: 502 });
  }
}

export const GET = forward;
export const POST = forward;
export const PUT = forward;
export const PATCH = forward;
export const DELETE = forward;
