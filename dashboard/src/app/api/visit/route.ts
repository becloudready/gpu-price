import { getCloudflareContext } from "@opennextjs/cloudflare";
import { dayKey, isBot, visitorId } from "@/lib/visitors";

export const dynamic = "force-dynamic";

type Statement = { bind(...v: unknown[]): Statement; run(): Promise<unknown>; first<T>(): Promise<T | null> };
type Db = { prepare(sql: string): Statement };

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json", "cache-control": "no-store" } });

let ready = false;
/** The table is small and private to this site, so it is created on first use. */
async function ensureTable(db: Db) {
  if (ready) return;
  await db.prepare("CREATE TABLE IF NOT EXISTS gpuprice_daily_visitors (day TEXT NOT NULL, vid TEXT NOT NULL, PRIMARY KEY (day, vid))").run();
  ready = true;
}

async function countFor(db: Db, day: string): Promise<number> {
  const row = await db.prepare("SELECT COUNT(*) AS n FROM gpuprice_daily_visitors WHERE day = ?").bind(day).first<{ n: number }>();
  return row?.n ?? 0;
}

async function context() {
  const { env } = await getCloudflareContext({ async: true });
  const e = env as unknown as { LEADS_DB?: Db; VISITOR_SALT?: string };
  return { db: e.LEADS_DB, salt: e.VISITOR_SALT };
}

/** Today's count, for pages that only display it. */
export async function GET() {
  const { db } = await context();
  if (!db) return json({ count: null });
  try {
    await ensureTable(db);
    return json({ count: await countFor(db, dayKey()) });
  } catch (e) {
    console.error("[visit] read failed", (e as Error).message);
    return json({ count: null });
  }
}

/** Records one visit (once per visitor per day) and returns today's count. Bots are not counted. */
export async function POST(req: Request) {
  const { db, salt } = await context();
  if (!db) return json({ count: null });
  const day = dayKey();
  try {
    await ensureTable(db);
    const ua = req.headers.get("user-agent");
    const ip = req.headers.get("cf-connecting-ip");
    if (salt && ip && !isBot(ua)) {
      const vid = await visitorId(salt, day, ip, ua ?? "");
      await db.prepare("INSERT OR IGNORE INTO gpuprice_daily_visitors (day, vid) VALUES (?, ?)").bind(day, vid).run();
      // Keep two days only: yesterday is no longer needed once the day has rolled over.
      await db.prepare("DELETE FROM gpuprice_daily_visitors WHERE day < ?").bind(dayKey(new Date(Date.now() - 2 * 86_400_000))).run();
    }
    return json({ count: await countFor(db, day) });
  } catch (e) {
    console.error("[visit] write failed", (e as Error).message);
    return json({ count: null });
  }
}
