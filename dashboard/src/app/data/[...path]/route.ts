import { readLake } from "@/lib/s3data";

export const dynamic = "force-dynamic";

export async function GET(_req: Request, ctx: { params: Promise<{ path: string[] }> }) {
  const { path } = await ctx.params;
  try {
    const body = await readLake(path.join("/"));
    if (body === null) return new Response("not found", { status: 404, headers: { "cache-control": "public, max-age=300" } });
    return new Response(body, {
      headers: {
        "content-type": "application/json; charset=utf-8",
        // browsers 5 min, Cloudflare edge 10 min, and keep serving stale up to a day if the origin is failing
        "cache-control": "public, max-age=300, s-maxage=600, stale-while-revalidate=3600, stale-if-error=86400",
        "x-content-type-options": "nosniff",
        "x-robots-tag": "noindex",
      },
    });
  } catch (e) {
    console.error("lake read failed", (e as Error).message);
    // do not leak bucket names or AWS error text to visitors
    return new Response("data temporarily unavailable", { status: 502, headers: { "cache-control": "no-store" } });
  }
}
