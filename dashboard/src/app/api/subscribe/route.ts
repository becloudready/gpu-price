import { NEWSLETTER_API } from "@/lib/site";

export const dynamic = "force-dynamic";

// Forwards newsletter signups to becloudready.com, which holds the Beehiiv credentials.
// No secrets live in this app.

const EMAIL = /^[^\s@]{1,64}@[^\s@]{1,255}\.[^\s@]{2,}$/;
const hits = new Map<string, number[]>(); // per-isolate, best effort; Cloudflare rate limiting is the real control
const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json", "cache-control": "no-store" } });

export async function POST(req: Request) {
  // Same-origin only, so other sites cannot use this as a free subscribe proxy from a browser.
  const origin = req.headers.get("origin");
  const site = process.env.NEXT_PUBLIC_SITE_URL ?? "https://gpuprice.becloudready.com";
  if (origin && origin !== site && !/^http:\/\/localhost(:\d+)?$/.test(origin)) return json({ error: "forbidden" }, 403);

  const ip = req.headers.get("cf-connecting-ip") ?? "local";
  const now = Date.now();
  const recent = (hits.get(ip) ?? []).filter((t) => now - t < 60_000);
  if (recent.length >= 5) return json({ error: "Too many attempts. Try again in a minute." }, 429);
  hits.set(ip, [...recent, now]);
  if (hits.size > 5000) hits.clear();

  let body: { email?: unknown; website?: unknown };
  try {
    body = await req.json();
  } catch {
    return json({ error: "Invalid request" }, 400);
  }
  if (body.website) return json({ ok: true }); // honeypot field: bots fill it, people never see it
  const email = typeof body.email === "string" ? body.email.trim().toLowerCase() : "";
  if (!EMAIL.test(email) || email.length > 320) return json({ error: "Enter a valid email address." }, 400);

  try {
    const res = await fetch(NEWSLETTER_API, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ email }),
      signal: AbortSignal.timeout(8000),
    });
    if (!res.ok) {
      console.error("newsletter upstream failed", res.status);
      return json({ error: "Could not subscribe right now. Please try again later." }, 502);
    }
    return json({ ok: true });
  } catch (e) {
    console.error("newsletter upstream error", (e as Error).message);
    return json({ error: "Could not subscribe right now. Please try again later." }, 502);
  }
}
