import { getCloudflareContext } from "@opennextjs/cloudflare";
import { loadHardware } from "@/lib/hardware";
import { ANY_SYSTEM, EMAIL, describe, validate, type LeadKind } from "@/lib/leads";

export const dynamic = "force-dynamic";

// The slice of the D1 API used here.
type Statement = { bind(...v: unknown[]): Statement; run(): Promise<{ meta?: { changes?: number } }>; first<T>(): Promise<T | null> };
type Db = { prepare(sql: string): Statement };

const MAX_PER_HOUR = 5; // per email address
const TYPE = { quote: "hardware_quote", cluster: "cluster_request", supplier: "hardware_vendor" } as const;
const PAGE = { quote: "/gpu-servers", cluster: "/gpu-clusters", supplier: "/list-your-gpus" } as const;
const TITLE = {
  quote: "Hardware quote request", cluster: "Cluster capacity request",
  supplier: "New GPU supplier", supplier_details: "Supplier added details",
} as const;

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json", "cache-control": "no-store" } });
const failed = () => json({ error: "Could not send your request. Please try again later." }, 502);

/** Best effort: the lead is already stored, so a Slack outage must not fail the visitor's request. */
async function notify(webhook: string | undefined, title: string, lines: (string | undefined)[]) {
  if (!webhook) return console.warn("[leads] LEAD_SLACK_WEBHOOK is not set; no notification sent");
  // Escaping stops visitor text from creating mentions or disguised links.
  const safe = lines.filter(Boolean).join("\n").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  try {
    const res = await fetch(webhook, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ text: `*${title}* (gpuprice)\n${safe}`, unfurl_links: false, unfurl_media: false }),
      signal: AbortSignal.timeout(4000),
    });
    if (!res.ok) console.error("[leads] Slack notification failed", res.status);
  } catch (e) {
    console.error("[leads] Slack notification error", (e as Error).name);
  }
}

export async function POST(req: Request) {
  const origin = req.headers.get("origin");
  const site = process.env.NEXT_PUBLIC_SITE_URL ?? "https://gpuprice.becloudready.com";
  if (origin && origin !== site && !/^http:\/\/localhost(:\d+)?$/.test(origin)) return json({ error: "forbidden" }, 403);

  let body: Record<string, unknown>;
  try {
    body = (await req.json()) ?? {};
  } catch {
    return json({ error: "Invalid request" }, 400);
  }
  if (body.hp) return json({ ok: true }); // honeypot

  const kind = body.kind as LeadKind;
  if (!["quote", "cluster", "supplier", "supplier_details"].includes(kind)) return json({ error: "Invalid request" }, 400);
  const checked = validate(kind, body);
  if ("error" in checked) return json({ error: checked.error }, 400);
  const v = checked.values;

  if (kind === "quote") {
    const known = [ANY_SYSTEM, ...((await loadHardware())?.offers.map((o) => o.product) ?? [])];
    if (!known.includes(v.product)) return json({ error: "Choose a system from the list." }, 400);
  }

  const { env } = await getCloudflareContext({ async: true });
  const { LEADS_DB: db, LEAD_SLACK_WEBHOOK: webhook } = env as unknown as { LEADS_DB?: Db; LEAD_SLACK_WEBHOOK?: string };
  if (!db) {
    console.error("[leads] LEADS_DB is not bound");
    return failed(); // never report success for a lead that was not stored
  }

  try {
    const message = describe(kind, v);
    if (kind === "supplier_details") {
      // Only the person who just did step 1 knows the id; it must match their email and be recent.
      const id = typeof body.id === "string" ? body.id : "";
      const email = typeof body.email === "string" ? body.email.trim().toLowerCase() : "";
      if (!id || !EMAIL.test(email) || !message) return json({ error: "Add at least one detail." }, 400);
      const since = new Date(Date.now() - 3_600_000).toISOString();
      const res = await db
        .prepare(
          `UPDATE leads SET message = message || char(10) || ? WHERE id = ? AND email = ?
           AND interest_type = 'hardware_vendor' AND created_at > ? AND length(message) < 3000`,
        )
        .bind(message, id, email, since)
        .run();
      if (!res.meta?.changes) return json({ error: "These details could not be added. We will ask by email." }, 409);
      await notify(webhook, TITLE[kind], [`Email: ${email}`, message]);
      return json({ ok: true });
    }

    const since = new Date(Date.now() - 3_600_000).toISOString();
    const recent = await db
      .prepare("SELECT COUNT(*) AS n FROM leads WHERE email = ? AND source_page = ? AND created_at > ?")
      .bind(v.email, PAGE[kind], since)
      .first<{ n: number }>();
    if ((recent?.n ?? 0) >= MAX_PER_HOUR) return json({ error: "Too many requests. Try again later." }, 429);

    const id = `lead_${crypto.randomUUID()}`;
    const name = v.name ?? v.company ?? v.email; // full_name is NOT NULL and only the quote form asks for it
    await db
      .prepare(
        `INSERT INTO leads (id, created_at, full_name, email, phone, company, interest_type, message, source_page)
         VALUES (?, ?, ?, ?, NULL, ?, ?, ?, ?)`,
      )
      .bind(id, new Date().toISOString(), name, v.email, v.company ?? null, TYPE[kind], message, PAGE[kind])
      .run();
    await notify(webhook, TITLE[kind], [v.name && `Name: ${v.name}`, `Email: ${v.email}`, v.company && `Company: ${v.company}`, message]);
    return json({ ok: true, id });
  } catch (e) {
    console.error("[leads] could not store lead", (e as Error).message);
    return failed();
  }
}
